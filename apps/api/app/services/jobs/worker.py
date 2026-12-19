"""`action-platform-api worker`: takes queued jobs from the database and hands each to the handler its context registered — the same services the API uses."""

import json
import logging
import os
import socket
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from contextlib import contextmanager
from datetime import timedelta
from typing import Any

from action_platform.core.exception import ActionPlatformError
from action_platform.plugins import acting_for, registry as plugin_registry
from action_platform.runtime import dispatch
from action_platform.runtime.settings import settings
from app.core.auth.crypto import Sealer
from app.core.auth.secrets import Secrets
from app.core.db.database import Database
from app.core.db.models import Job
from app.core.shared.clock import now
from app.modules.agents import AgentJob, SessionSweep
from app.modules.events import watch_changes
from app.modules.governance import ApprovalJob, ApprovalSweep
from app.modules.live import LiveJob, LivePrune, OfflineSweep
from app.repositories.configuration.config_store import use_freezes
from app.repositories.workspace.registry import Registry
from app.repositories.workspace.source import configure_registry, get_registry
from app.services.ai_fix.health import SandboxHealth, check_sandbox
from app.services.ai_fix.sandbox import SandboxConfig
from app.services.integrations import plugins
from app.services.integrations.hosts import AppHostCredentials
from app.services.integrations.plugins import ConnectionSweep
from app.services.integrations.secrets import organization_secrets
from app.services.jobs import (  # noqa: F401 — registers the job kinds
    JobQueue,
    handlers as _handlers,
)
from app.services.jobs.journal import JobJournal
from app.services.jobs.kinds import Kind
from app.services.jobs.locks import DEPLOY, STACK, Busy, JobLocks, keys_of
from app.services.jobs.logs import JobLogs
from app.services.jobs.queue import ORG_CAP, ROLLOUT_AGAIN, loads
from app.services.jobs.registry import JobServices, handlers, locks_of
from app.services.jobs.retention import RetentionSweep
from app.services.jobs.workers import BEAT_EVERY, Workers
from app.services.organization import InvitationSender
from app.services.projects.sync_sweep import SyncSweep
from app.services.protection import ProtectionSweep
from app.services.scopes import HealthSweep
from app.services.security import SecuritySweep
from app.services.workspace.cleanup import remove_old_clones
from app.services.workspace.frozen import FrozenConfig
from app.services.workspace.git_auth import use_resolver

log = logging.getLogger("action_platform.worker")

ASYNC_ROUTES = {
    "sync": "app.sync",
    "release": "app.release",
    "deploy": "app.release",
    "merge": "app.release",
    "push": "app.flow",
}


HEARTBEAT_SECONDS = 60.0
FIRST_SWEEP = timedelta(minutes=5)
FIRST_SYNC_SWEEP = timedelta(minutes=1)
FIRST_SECURITY_SWEEP = timedelta(minutes=30)
FIRST_CHECK_SWEEP = timedelta(minutes=10)
FIRST_HEALTH_SWEEP = timedelta(minutes=1)
FIRST_RETENTION_SWEEP = timedelta(hours=1)
FIRST_SESSION_SWEEP = timedelta(minutes=1)
SANDBOX_CHECK_EVERY = 60.0
FOLLOWERS = 16


def worker_name() -> str:
    return f"{socket.gethostname()}:{uuid.uuid4().hex[:8]}"


class Worker:
    def __init__(
        self,
        database: Database,
        secrets: Secrets | None,
        name: str | None = None,
        registry: Registry | None = None,
    ) -> None:
        watch_changes()
        self.database = database
        self.secrets = secrets
        self.sealer = Sealer(secrets) if secrets else None
        self.queue = JobQueue(database)
        self.logs = JobLogs(database)
        self.locks = JobLocks(database)
        self.name = name or worker_name()
        self.workers = Workers(database)
        self.started_at = now()
        self.org_cap: int | None = ORG_CAP
        self.stopping = threading.Event()
        self.check_sandbox: Callable[[], SandboxHealth] = lambda: check_sandbox(
            SandboxConfig.from_env()
        )
        self.sandbox_checked: tuple[float, str] | None = None
        self.following: set[str] = set()

        if registry is None:
            configure_registry(database)
            registry = get_registry()

        self.registry = registry
        use_resolver(AppHostCredentials(database, self.sealer))
        use_freezes(FrozenConfig(registry.store.database))
        self.listener = self.queue.listener()
        self.handlers = handlers(
            JobServices(
                database,
                self.sealer,
                registry,
                InvitationSender.from_env(os.environ, settings.api.public_url),
            )
        )
        plugin_registry.use_options(plugins.organization_options(database, self.sealer))

    def run(
        self,
        interval: float = 2.0,
        once: bool = False,
        concurrency: int = 1,
        kinds: list[str] | None = None,
        org_cap: int | None = ORG_CAP,
        exclude: list[str] | None = None,
    ) -> int:
        """Claim and run jobs until the queue is empty (`once`) or forever; `concurrency` jobs at a time, each on its own thread, every kind but `exclude` or only `kinds`, at most `org_cap` running at once per organization across every worker."""
        self.org_cap = org_cap
        wanted = self.taken(kinds, exclude)

        if not wanted:
            raise ActionPlatformError(
                "the worker takes no job kind: check --kinds and --exclude-kinds"
            )

        if not once:
            self._remove_old_clones()

        if not once and Kind.PROTECTION_SWEEP in wanted:
            self._schedule_sweep()

        if not once and Kind.SYNC_SWEEP in wanted:
            self._schedule_sync_sweep()

        if not once and Kind.SECURITY_SWEEP in wanted:
            self._schedule_security_sweep()

        if not once and Kind.CONNECTION_SWEEP in wanted:
            self._schedule_check_sweep()

        if not once and Kind.HEALTH_SWEEP in wanted:
            self._schedule_health_sweep()

        if not once and Kind.RETENTION_SWEEP in wanted:
            self._schedule_retention_sweep()

        if not once and ApprovalJob.SWEEP in wanted:
            self._schedule_approval_sweep()

        if not once and LiveJob.SWEEP in wanted:
            self._schedule_live(OfflineSweep, "live sweep")

        if not once and LiveJob.PRUNE in wanted:
            self._schedule_live(LivePrune, "live prune")

        if not once and AgentJob.SWEEP in wanted:
            self._schedule_session_sweep()

        with self.beating(wanted):
            if concurrency <= 1:
                return self._run_serial(interval, once, wanted)

            return self._run_pool(interval, once, concurrency, wanted)

    def stop(self) -> None:
        """Shut down: claim nothing more, and hand back resumable a deploy that follows a run."""
        log.info("worker %s stops", self.name)
        self.stopping.set()

    def taken(
        self, kinds: list[str] | None = None, exclude: list[str] | None = None
    ) -> list[str]:
        """The registered kinds this worker claims: `kinds` or every one, less `exclude`."""
        skip = set(exclude or ())

        return [
            k
            for k in (kinds or sorted(self.handlers))
            if k in self.handlers and k not in skip
        ]

    def unknown(self, *lists: list[str] | None) -> list[str]:
        return sorted(
            {k for names in lists for k in names or () if k not in self.handlers}
        )

    def _remove_old_clones(self) -> None:
        try:
            remove_old_clones(settings.workspaces.root)
        except Exception:
            log.warning("old clones not removed", exc_info=True)

    def _schedule_sweep(self) -> None:
        try:
            ProtectionSweep(self.database, self.queue).schedule(FIRST_SWEEP)
        except Exception:
            log.warning("protection sweep not scheduled", exc_info=True)

    def _schedule_sync_sweep(self) -> None:
        try:
            SyncSweep(self.database, self.queue).schedule(FIRST_SYNC_SWEEP)
        except Exception:
            log.warning("sync sweep not scheduled", exc_info=True)

    def _schedule_security_sweep(self) -> None:
        try:
            SecuritySweep(self.database, self.queue).schedule(FIRST_SECURITY_SWEEP)
        except Exception:
            log.warning("security sweep not scheduled", exc_info=True)

    def _schedule_check_sweep(self) -> None:
        try:
            ConnectionSweep(self.database, self.queue).schedule(FIRST_CHECK_SWEEP)
        except Exception:
            log.warning("connection sweep not scheduled", exc_info=True)

    def _schedule_health_sweep(self) -> None:
        try:
            HealthSweep(self.database, self.queue).schedule(FIRST_HEALTH_SWEEP)
        except Exception:
            log.warning("health sweep not scheduled", exc_info=True)

    def _schedule_approval_sweep(self) -> None:
        try:
            ApprovalSweep(self.database, self.queue, None).schedule(timedelta(0))
        except Exception:
            log.warning("approval sweep not scheduled", exc_info=True)

    def _schedule_live(self, schedule: Any, name: str) -> None:
        try:
            schedule(self.database, self.queue).schedule(timedelta(0))
        except Exception:
            log.warning("%s not scheduled", name, exc_info=True)

    def _schedule_session_sweep(self) -> None:
        try:
            SessionSweep(self.database, self.queue).schedule(FIRST_SESSION_SWEEP)
        except Exception:
            log.warning("agent sessions sweep not scheduled", exc_info=True)

    def _schedule_retention_sweep(self) -> None:
        try:
            RetentionSweep(
                self.database,
                self.queue,
                settings.database.job_retention_days,
                settings.database.event_retention_days,
            ).schedule(FIRST_RETENTION_SWEEP)
        except Exception:
            log.warning("retention sweep not scheduled", exc_info=True)

    def beat(self, kinds: list[str]) -> None:
        try:
            self.workers.beat(
                self.name,
                kinds,
                socket.gethostname(),
                self.started_at,
                self.sandbox(kinds),
            )
        except Exception:
            log.warning("worker heartbeat failed", exc_info=True)

    def sandbox(self, kinds: list[str]) -> str | None:
        """What this worker's Fix with AI sandbox can do, checked at most once a minute; None when it does not take `ai_fix`."""
        if Kind.AI_FIX not in kinds:
            return None

        moment = time.monotonic()

        if (
            self.sandbox_checked
            and moment - self.sandbox_checked[0] < SANDBOX_CHECK_EVERY
        ):
            return self.sandbox_checked[1]

        try:
            health = self.check_sandbox()
        except Exception as e:
            health = SandboxHealth("unavailable", f"the sandbox check failed: {e}")

        report = json.dumps(health.as_dict())
        self.sandbox_checked = (moment, report)

        return report

    @contextmanager
    def beating(self, kinds: list[str]) -> Iterator[None]:
        """Heartbeat in the background while the loop runs."""
        stop = threading.Event()
        self.beat(kinds)

        try:
            self.workers.forget_old()
        except Exception:
            log.debug("old workers not forgotten", exc_info=True)

        def run() -> None:
            while not stop.wait(BEAT_EVERY):
                self.beat(kinds)

        thread = threading.Thread(target=run, name=f"{self.name}:alive", daemon=True)
        thread.start()

        try:
            yield
        finally:
            stop.set()
            thread.join(timeout=5)

    def _idle(self, interval: float) -> None:
        """Sleep until something is enqueued or `interval` passes — whichever the database allows."""
        if self.listener is None:
            time.sleep(interval)
        else:
            self.listener.wait(interval)

    def _run_serial(self, interval: float, once: bool, kinds: list[str]) -> int:
        done = 0

        while not self.stopping.is_set():
            self.queue.reap()
            job = self.queue.claim(self.name, kinds, self.org_cap)

            if job is None:
                if once:
                    return done

                self._idle(interval)
                continue

            self.handle(job)
            done += 1

        return done

    def _run_pool(
        self, interval: float, once: bool, concurrency: int, kinds: list[str]
    ) -> int:
        done = 0
        live: set[Future] = set()

        with ThreadPoolExecutor(
            max_workers=concurrency + FOLLOWERS, thread_name_prefix=self.name
        ) as pool:
            while True:
                live = {f for f in live if not f.done()}

                if self.stopping.is_set():
                    wait(live)

                    return done

                self.queue.reap()
                job = (
                    self.queue.claim(self.name, kinds, self.org_cap)
                    if self.free(len(live), concurrency)
                    else None
                )

                if job is None:
                    if once and not live:
                        return done

                    if once:
                        wait(live, timeout=0.05, return_when=FIRST_COMPLETED)
                        continue

                    self._idle(interval if not live else min(interval, 0.5))
                    continue

                live.add(pool.submit(self.handle, job))
                done += 1

    def free(self, live: int, concurrency: int) -> bool:
        """Whether a slot is free: a job that only follows a run it dispatched leaves its slot to another, up to `FOLLOWERS` of them."""
        return (
            live - len(self.following) < concurrency and live < concurrency + FOLLOWERS
        )

    @contextmanager
    def holding(self, id: str) -> Iterator[None]:
        """Keep job `id`'s lock fresh while it runs, so a deploy that follows a long pipeline is not handed to another worker as lost."""
        stop = threading.Event()

        def beat() -> None:
            while not stop.wait(HEARTBEAT_SECONDS):
                try:
                    self.queue.touch(id, self.name)
                except Exception:
                    log.warning("job %s: lock refresh failed", id, exc_info=True)

        thread = threading.Thread(target=beat, name=f"{self.name}:beat", daemon=True)
        thread.start()

        try:
            yield
        finally:
            stop.set()
            thread.join(timeout=5)

    def handle(self, job: Job) -> None:
        handler = self.handlers.get(job.kind)

        if handler is None:
            self.queue.fail(job.id, f"no handler for {job.kind}", retry=False)

            return

        payload = loads(job.payload)
        names = locks_of(job.kind)

        try:
            keys = keys_of(names, job.app_id, payload)

            with self.locks.hold(keys) as held:
                if not held:
                    reason = self.locks_reason(job, keys)
                    log.info("job %s %s waits: %s", job.kind, job.id, reason)
                    self.queue.defer(job.id, self.name, reason=reason)

                    return

                held_by = self._behind_rollout(job, payload)

                if DEPLOY in names and held_by:
                    log.info("job %s %s waits: %s", job.kind, job.id, held_by)
                    self.queue.defer(job.id, self.name, ROLLOUT_AGAIN, held_by)

                    return

                self._run(job, handler, payload)
        except Exception:
            log.exception("job %s %s: lock failed", job.kind, job.id)
            self._defer_quietly(job)

    def _behind_rollout(self, job: Job, payload: dict[str, Any]) -> str | None:
        """A deploy queued while a deployment run step by step still holds its scope waits for it; the rollout's own steps go on. The answer says what holds it."""
        if job.kind != "deploy" or not job.app_id:
            return None

        body = payload.get("body") or {}

        if body.get("dry_run"):
            return None

        stage = str(body.get("stage") or "")
        status = self.queue.held_rollout(job.app_id, stage)

        if status is None:
            return None

        return f"a deployment to {stage or 'the default scope'} run step by step is {status} and holds the scope"

    def locks_reason(self, job: Job, keys: list[str]) -> str:
        """Which lock the job found held, and the running job of the app that holds it when one does."""
        holder = self.queue.holder(job.id, job.app_id, keys)
        what = ", ".join(describe(k) for k in keys)

        if holder is None:
            return f"{what} is held"

        return f"{what} is held by {holder.kind} job {holder.id[:8]}"

    def known_secrets(self, job: Job) -> frozenset[str]:
        """The secrets the job's organization stored, masked verbatim in its log; none when they cannot be read, the known shapes are still masked."""
        try:
            return organization_secrets(
                self.database, self.sealer, job.organization_id or ""
            )
        except Exception:
            log.warning("job %s: secrets to mask not read", job.id, exc_info=True)

            return frozenset()

    def _defer_quietly(self, job: Job) -> None:
        try:
            self.queue.defer(job.id, self.name)
        except Exception:
            log.warning("job %s not deferred", job.id, exc_info=True)

    def _run(self, job: Job, handler: Any, payload: dict[str, Any]) -> None:
        payload = {**payload, "job_id": job.id, "attempt": job.attempts}

        journal = JobJournal(self.database, job.id, self.stopping, self.following)

        with (
            self.logs.record(job.id, self.known_secrets(job)) as recorder,
            self.holding(job.id),
            dispatch.journal(journal),
            acting_for(job.organization_id or ""),
        ):
            log.info("job %s %s starts (attempt %s)", job.kind, job.id, job.attempts)

            try:
                result = handler(payload)
            except dispatch.Suspended:
                log.info("job %s %s handed back: the worker stops", job.kind, job.id)
                self.queue.defer(job.id, self.name, timedelta(0))

                return
            except Busy as e:
                keys = str(e).split(", ")
                reason = self.locks_reason(job, keys)
                log.info("job %s %s waits: %s", job.kind, job.id, reason)
                self.queue.defer(job.id, self.name, reason=reason)

                return
            except ActionPlatformError as e:
                log.warning("job %s %s refused: %s", job.kind, job.id, e)
                recorder.flush()
                self.queue.fail(job.id, str(e), retry=False)

                return
            except Exception as e:
                log.exception("job %s %s failed", job.kind, job.id)
                recorder.flush()
                self.queue.fail(job.id, f"{type(e).__name__}: {e}")

                return

            log.info("job %s %s done", job.kind, job.id)

        self.queue.finish(job.id, result)


def describe(key: str) -> str:
    """A lock key as a person reads it."""
    name, _, rest = key.partition(":")

    if name == DEPLOY:
        scope = rest.partition(":")[2]

        return f"the deploy lock of scope {scope or 'default'}"

    if name == STACK:
        return f"the deploy lock of stack {rest}"

    return {
        "workspace": "the app's clone",
        "protection": "the app's branch protection",
        "security": "the app's security scan",
    }.get(name, key)
