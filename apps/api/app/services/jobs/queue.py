import contextlib
import json
import logging
import os
import uuid
from datetime import datetime, timedelta
from typing import Any, Optional

from action_platform.core.exception import ActionPlatformError
from app.core.db import DbSession
from app.core.db.database import Database
from app.core.db.models import Job
from app.core.shared.clock import now
from app.repositories.deployments import RolloutStore
from app.repositories.jobs import DuplicateJob, JobApps, JobLogStore, JobStore
from app.services.jobs.kinds import Kind
from app.services.jobs.locks import keys_of
from app.services.jobs.registry import locks_of
from app.services.jobs.workers import Workers, lacks_worker

MAX_ATTEMPTS = 3
CHANNEL = "ap_jobs"
log = logging.getLogger(__name__)


def loads(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}

    try:
        data = json.loads(raw)
    except ValueError:
        log.warning("corrupt job json ignored", exc_info=True)

        return {}

    return data if isinstance(data, dict) else {}


class Listener:
    """A raw psycopg connection on LISTEN; `wait(timeout)` returns True when a notification arrived, False on timeout, and reconnects on the next call after an error."""

    def __init__(self, database: Any) -> None:
        self.database = database
        self.connection: Any = None

    def _connect(self) -> Any:
        connection = self.database.engine.raw_connection()
        driver = connection.driver_connection
        driver.autocommit = True
        driver.execute(f"LISTEN {CHANNEL}")

        return connection

    def wait(self, timeout: float) -> bool:
        try:
            if self.connection is None:
                self.connection = self._connect()

            driver = self.connection.driver_connection
            generator = driver.notifies(timeout=timeout)

            for _ in generator:
                generator.close()
                return True

            return False
        except Exception:
            log.debug("listener reconnects", exc_info=True)
            self.close()

            return False

    def close(self) -> None:
        if self.connection is not None:
            with contextlib.suppress(Exception):
                self.connection.close()

            self.connection = None


STALE_AFTER = timedelta(minutes=5)
DEAD_AFTER = timedelta(minutes=2)
REDEPLOY = "the worker restarted before the run was known; redeploy"
SETTLE_EVERY = timedelta(minutes=1)
BACKOFF = timedelta(seconds=30)
BUSY_AGAIN = timedelta(seconds=5)
ROLLOUT_AGAIN = timedelta(seconds=30)
LIVE = ("queued", "running")
LOWEST, SCHEDULED, USER = 0, 1, 2
ORG_CAP = 4
DEPLOYING = ("deploy", "deploy_step", "migrate_name")


class JobQueue:
    """Queued work in the `job` table: one row per unit, claimed by workers with `SKIP LOCKED` on Postgres and a compare-and-set elsewhere."""

    def __init__(self, database: Database) -> None:
        self.database = database
        self.settled: datetime | None = None

    def enqueue_next(self, kind: str, after: timedelta, priority: int) -> None:
        """Queue `kind` to run `after` from now unless one is already waiting: how a sweep schedules its next round."""
        with self.database.session() as s:
            waiting = JobStore(s).queued_of_kind(kind)

        if waiting is None:
            self.enqueue(kind, {}, run_after=now() + after, priority=priority)

    def enqueue(
        self,
        kind: str,
        payload: dict[str, Any],
        organization_id: str | None = None,
        app_id: str | None = None,
        dedupe_key: str | None = None,
        run_after: datetime | None = None,
        priority: int = USER,
    ) -> Job:
        """`priority`: USER first, SCHEDULED next, LOWEST last; a request that joins a live job under `dedupe_key` raises that job's priority to its own, and so does one that loses the race to queue it."""
        try:
            return self._enqueue(
                kind,
                payload,
                organization_id,
                app_id,
                dedupe_key,
                run_after,
                priority,
            )
        except DuplicateJob:
            if not dedupe_key:
                raise

            return self._enqueue(
                kind,
                payload,
                organization_id,
                app_id,
                dedupe_key,
                run_after,
                priority,
            )

    def _enqueue(
        self,
        kind: str,
        payload: dict[str, Any],
        organization_id: str | None,
        app_id: str | None,
        dedupe_key: str | None,
        run_after: datetime | None,
        priority: int,
    ) -> Job:
        with self.database.session() as s:
            if dedupe_key:
                live = next(
                    iter(JobStore(s).deduped(kind, app_id, dedupe_key, LIVE)), None
                )

                if live is not None:
                    if live.priority < priority:
                        live.priority = priority
                        live.updated_at = now()

                    return live

                for stale in JobStore(s).deduped(kind, app_id, dedupe_key):
                    stale.dedupe_key = None

            job = Job(
                id=str(uuid.uuid4()),
                kind=kind,
                status="queued",
                organization_id=organization_id,
                app_id=app_id,
                dedupe_key=dedupe_key,
                payload=json.dumps(payload),
                run_after=run_after or now(),
                priority=priority,
            )
            JobStore(s).insert(job)
            self._notify(s)

            return job

    def record(
        self,
        kind: str,
        payload: dict[str, Any],
        result: Any,
        organization_id: str | None = None,
        app_id: str | None = None,
        session: DbSession | None = None,
    ) -> Job:
        """A call that already ran inline, kept as a finished job so it is listed and audited like the ones the worker runs; in `session` when the caller's transaction must hold it too."""
        moment = now()
        job = Job(
            id=str(uuid.uuid4()),
            kind=kind,
            status="done",
            organization_id=organization_id,
            app_id=app_id,
            payload=json.dumps(payload),
            result=json.dumps(result, default=str),
            run_after=moment,
            finished_at=moment,
            created_at=moment,
            updated_at=moment,
        )

        if session is not None:
            session.add(job)
            session.flush()
            self._said(session, job.id, "done", moment)

            return job

        with self.database.session() as s:
            s.add(job)
            s.flush()
            self._said(s, job.id, "done", moment)

            return job

    def ensure(
        self,
        kind: str,
        payload: dict[str, Any],
        dedupe_key: str,
        organization_id: str | None = None,
        app_id: str | None = None,
        run_after: datetime | None = None,
    ) -> Job:
        """One queued job of `kind` under `dedupe_key`, due at `run_after` or sooner: a queued one is brought forward, never pushed back; a running one keeps running and a new one is queued after it, and a request that loses the race to queue it joins the winner."""
        try:
            return self._ensure(
                kind, payload, dedupe_key, organization_id, app_id, run_after
            )
        except DuplicateJob:
            return self._ensure(
                kind, payload, dedupe_key, organization_id, app_id, run_after
            )

    def _ensure(
        self,
        kind: str,
        payload: dict[str, Any],
        dedupe_key: str,
        organization_id: str | None,
        app_id: str | None,
        run_after: datetime | None,
    ) -> Job:
        moment = run_after or now()

        with self.database.session() as s:
            queued = next(
                iter(JobStore(s).deduped(kind, app_id, dedupe_key, ("queued",))), None
            )

            if queued is not None:
                if moment < queued.run_after:
                    queued.run_after = moment
                    queued.updated_at = now()
                    self._notify(s)

                return queued

            for other in JobStore(s).deduped(kind, app_id, dedupe_key):
                other.dedupe_key = None

            s.flush()
            job = Job(
                id=str(uuid.uuid4()),
                kind=kind,
                status="queued",
                organization_id=organization_id,
                app_id=app_id,
                dedupe_key=dedupe_key,
                payload=json.dumps(payload),
                run_after=moment,
            )
            JobStore(s).insert(job)
            self._notify(s)

            return job

    def _notify(self, s: DbSession) -> None:
        """Wake listening workers; PostgreSQL only, a no-op elsewhere, and never a reason for the enqueue to fail."""
        if self.database.dialect != "postgresql":
            return

        try:
            JobStore(s).notify(CHANNEL)
        except Exception:
            log.debug("NOTIFY %s failed", CHANNEL, exc_info=True)

    def listener(self) -> Optional["Listener"]:
        """A connection that waits for enqueues, or None where the database cannot push."""
        if self.database.dialect != "postgresql":
            return None

        return Listener(self.database)

    def get(self, id: str) -> Job | None:
        with self.database.session() as s:
            return s.get(Job, id)

    def for_app(
        self,
        app_id: str,
        limit: int = 20,
        kind: str | None = None,
        kinds: list[str] | None = None,
        offset: int = 0,
    ) -> list[Job]:
        with self.database.session() as s:
            return JobStore(s).of_app(app_id, limit, kind, kinds, offset)

    def count_for_app(
        self, app_id: str, kind: str | None = None, kinds: list[str] | None = None
    ) -> int:
        with self.database.session() as s:
            return JobStore(s).count_of_app(app_id, kind, kinds)

    def live_deploy(self, app_id: str, stage: str) -> Job | None:
        """The deploy (or preflight) of the app still queued or running for `stage` — one at a time per environment."""
        with self.database.session() as s:
            for job in JobStore(s).of_kinds(app_id, DEPLOYING, LIVE):
                body = loads(job.payload).get("body") or {}

                if (body.get("stage") or "") == stage:
                    return job

            return None

    def held_rollout(self, app_id: str, stage: str) -> str | None:
        """The status of a deployment run step by step that still holds `stage` — paused or waiting for approval holds it as much as running."""
        with self.database.session() as s:
            found = RolloutStore(s).held(app_id, stage)

            return found.status if found is not None else None

    def holder(self, id: str, app_id: str | None, keys: list[str]) -> Job | None:
        """The running job of the app, other than `id`, whose locks include one of `keys`."""
        if not app_id or not keys:
            return None

        wanted = set(keys)

        with self.database.session() as s:
            for job in JobStore(s).running_besides(app_id, id):
                if wanted & set(
                    keys_of(locks_of(job.kind), app_id, loads(job.payload))
                ):
                    return job

        return None

    def projects_being_destroyed(self, organization_ids: list[str]) -> set[str]:
        """The projects of the organizations with a `destroy_project` job still queued or running."""
        if not organization_ids:
            return set()

        with self.database.session() as s:
            rows = JobStore(s).of_organizations(
                Kind.DESTROY_PROJECT, organization_ids, LIVE
            )

            return {str(loads(j.payload).get("project_id") or "") for j in rows} - {""}

    def apps_being_destroyed(self, organization_ids: list[str]) -> set[str]:
        """The apps of the organizations with a `destroy` job still queued or running."""
        with self.database.session() as s:
            return JobApps(s).with_jobs(Kind.DESTROY, LIVE, organization_ids)

    def claim(
        self,
        worker: str,
        kinds: list[str] | None = None,
        org_cap: int | None = ORG_CAP,
    ) -> Job | None:
        """The due job to run next: highest priority, then oldest; an organization with `org_cap` jobs running waits for one to end (none or 0 caps nothing)."""
        moment = now()

        with self.database.session() as s:
            store = JobStore(s)
            job = store.next_due(
                moment, kinds, org_cap, self.database.dialect == "postgresql"
            )

            if job is None:
                return None

            if not store.take(job.id, worker, moment):
                return None

            s.refresh(job)

            return job

    def touch(self, id: str, worker: str) -> None:
        """The worker still holds job `id`: its lock moves to now, so `reap` leaves a long job alone."""
        moment = now()

        with self.database.session() as s:
            JobStore(s).touch(id, worker, moment)

    def defer(
        self,
        id: str,
        worker: str,
        delay: timedelta = BUSY_AGAIN,
        reason: str | None = None,
    ) -> None:
        """Job `id` found a lock it needs held: back to the queue for a later turn, without spending an attempt; `reason` is what it waits for, shown while it is queued."""
        moment = now()

        with self.database.session() as s:
            job = s.get(Job, id)

            if job is None or job.status != "running" or job.locked_by != worker:
                return

            job.status = "queued"
            job.attempts = job.attempts - 1
            job.run_after = moment + delay
            job.locked_at = None
            job.locked_by = None
            job.updated_at = moment
            job.payload = _waiting(job.payload, reason, moment)

    def finish(self, id: str, result: Any) -> None:
        moment = now()

        with self.database.session() as s:
            job = s.get(Job, id)

            if job is None:
                return

            job.status = "done"
            self._said(s, id, "done", moment)
            job.result = json.dumps(result, default=str)
            job.error = None
            job.finished_at = moment
            job.updated_at = moment
            job.locked_at = None
            job.locked_by = None

    def fail(self, id: str, error: str, retry: bool = True) -> None:
        moment = now()

        with self.database.session() as s:
            job = s.get(Job, id)

            if job is None:
                return

            again = retry and job.attempts < MAX_ATTEMPTS
            job.status = "queued" if again else "failed"
            self._said(
                s, id, f"{'retry after' if again else 'failed'}: {error}", moment
            )
            job.error = error[:4000]
            job.updated_at = moment
            job.locked_at = None
            job.locked_by = None

            if again:
                job.run_after = moment + BACKOFF * (2 ** (job.attempts - 1))
                job.payload = _waiting(
                    job.payload, f"a retry after: {error[:300]}", moment
                )
            else:
                job.finished_at = moment
                self._close_deployments(s, id, job.error, moment)

    def reap(self) -> int:
        """Hand back the running jobs whose worker is gone — its lock not refreshed for `STALE_AFTER`, or the worker not beating for `DEAD_AFTER`: a deploy that stored its run is queued to follow that run again, one that did not fails, any other job is queued again while it has attempts left."""
        moment = now()
        with self.database.session() as s:
            lost = JobStore(s).lost(
                moment - STALE_AFTER,
                moment - DEAD_AFTER,
                self.database.dialect == "postgresql",
            )

            for job in lost:
                self._lost(s, job, moment)

        if self.settled is None or moment - self.settled >= SETTLE_EVERY:
            self.settle()

        return len(lost)

    def settle(self) -> int:
        """Fail the deployments still queued or running whose job already failed, with the job's error."""
        moment = now()
        self.settled = moment

        with self.database.session() as s:
            rows = JobStore(s).unsettled()

            for row, error in rows:
                row.status = "failure"
                row.error = (error or "the job failed")[:4000]
                row.finished_at = moment

            return len(rows)

    @staticmethod
    def _said(s: DbSession, id: str, line: str, moment: datetime) -> None:
        """The outcome as the job's only line, when it ends having written none."""
        logs = JobLogStore(s)

        if not logs.count(id):
            logs.add(id, line[:4000], moment)

    def _lost(self, s: DbSession, job: Job, moment: datetime) -> None:
        JobLogStore(s).add(
            job.id,
            f"the worker running this job was lost (attempt {job.attempts})",
            moment,
        )
        payload = loads(job.payload)
        body = found if isinstance(found := payload.get("body"), dict) else {}
        job.locked_at = None
        job.locked_by = None
        job.updated_at = moment

        if job.kind == "deploy" and not body.get("dry_run"):
            if payload.get("dispatched"):
                job.status = "queued"
                job.attempts = max(job.attempts - 1, 0)
                job.run_after = moment
                job.error = "worker lost; following its run again"
                self._notify(s)

                return

            job.status = "failed"
            job.error = REDEPLOY
            job.finished_at = moment
            self._close_deployments(s, job.id, REDEPLOY, moment)

            return

        if job.attempts >= MAX_ATTEMPTS:
            job.status = "failed"
            job.error = "worker lost"
            job.finished_at = moment
            self._close_deployments(s, job.id, job.error, moment)

            return

        job.status = "queued"
        job.error = "worker lost"

    @staticmethod
    def _close_deployments(
        s: DbSession, job_id: str, error: str, moment: datetime
    ) -> None:
        """The job failed for good: its deployments still queued or running fail with its error."""
        JobStore(s).close_deployments(job_id, error, moment)

    def live_kinds(self) -> set[str]:
        return Workers(self.database).live_kinds()

    def depth(self, organization_id: str | None = None) -> dict[str, dict[str, Any]]:
        """Per job kind: queued and running counts and the oldest queued wait, for one organization or all."""
        out: dict[str, dict[str, Any]] = {}

        with self.database.session() as s:
            for kind, status, count, oldest in JobStore(s).depth(LIVE, organization_id):
                row = out.setdefault(
                    kind, {"queued": 0, "running": 0, "oldest_queued": None}
                )
                row[status] = int(count)

                if status == "queued":
                    row["oldest_queued"] = oldest

        return out

    def waiting(self, job: Job, org_cap: int | None = None) -> str | None:
        """Why a queued job has not started: the lock or rollout it found held, a retry's wait, the organization's cap, or every worker busy; None once it runs."""
        if job.status != "queued":
            return None

        moment = now()
        noted = loads(job.payload).get("waiting") or {}
        reason = noted.get("reason") if isinstance(noted, dict) else None

        if job.run_after > moment:
            due = f"{job.run_after:%H:%M:%S} UTC"

            return f"{reason}; tries again at {due}" if reason else f"due at {due}"

        cap = org_cap if org_cap is not None else org_cap_setting()

        with self.database.session() as s:
            store = JobStore(s)
            running = store.busy_count()
            mine = store.busy_count(job.organization_id) if job.organization_id else 0

        if cap and mine >= cap:
            return (
                f"the organization already runs {mine} jobs; at most {cap} run at once "
                "(AP_WORKER_ORG_CAP)"
            )

        if reason:
            return f"{reason}; its turn comes when a worker is free"

        return (
            f"every worker slot is busy: {running} jobs are running "
            "(AP_WORKER_CONCURRENCY sets how many run at once)"
        )

    @staticmethod
    def view(job: Job, live: set[str] | None = None) -> dict[str, Any]:
        payload = loads(job.payload)
        body = found if isinstance(found := payload.get("body"), dict) else {}

        return {
            "id": job.id,
            "kind": job.kind,
            "status": job.status,
            "app_id": job.app_id,
            "attempts": job.attempts,
            "stage": body.get("stage"),
            "dry_run": body.get("dry_run"),
            "version": body.get("version"),
            "force_reason": (body.get("reason") or None)
            if body.get("force") or body.get("skip_gates")
            else None,
            "skipped_gates": body.get("skip_gates") or None,
            "started_at": job.locked_at,
            "user_id": payload.get("user_id") or payload.get("by"),
            "result": _result(job.result),
            "error": job.error,
            "no_worker": live is not None
            and lacks_worker(job.status, job.kind, job.run_after, live, now()),
            "created_at": job.created_at,
            "updated_at": job.updated_at,
            "finished_at": job.finished_at,
        }


def _result(raw: str | None) -> Any:
    if not raw:
        return None

    try:
        return json.loads(raw)
    except ValueError:
        return None


def org_cap_setting() -> int:
    try:
        return int(os.environ.get("AP_WORKER_ORG_CAP", ORG_CAP))
    except ValueError:
        return ORG_CAP


def _waiting(raw: str | None, reason: str | None, moment: datetime) -> str:
    payload = loads(raw)

    if reason:
        payload["waiting"] = {"reason": reason[:500], "at": moment.isoformat()}
    else:
        payload.pop("waiting", None)

    return json.dumps(payload)


def retried(error: Exception, payload: dict[str, Any]) -> bool:
    """The worker runs the job again: an unexpected error with attempts left, not a refusal."""
    if isinstance(error, ActionPlatformError):
        return False

    return int(payload.get("attempt") or MAX_ATTEMPTS) < MAX_ATTEMPTS
