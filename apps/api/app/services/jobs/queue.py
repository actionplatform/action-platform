import contextlib
import json
import logging
import os
import uuid
from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy import func, or_, select, text, update

from app.core.db import DbSession
from app.core.db.database import Database
from app.core.db.models import Deployment, Job, Worker
from app.core.shared.clock import now
from app.repositories.deployments import RolloutStore
from app.repositories.jobs import JobApps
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
DEPLOYING = ("deploy", "deploy_step")
FOLLOWING = '"dispatched"'


class JobQueue:
    """Queued work in the `job` table: one row per unit, claimed by workers with `SKIP LOCKED` on Postgres and a compare-and-set elsewhere."""

    def __init__(self, database: Database) -> None:
        self.database = database
        self.settled: datetime | None = None

    def enqueue_next(self, kind: str, after: timedelta, priority: int) -> None:
        """Queue `kind` to run `after` from now unless one is already waiting: how a sweep schedules its next round."""
        with self.database.session() as s:
            waiting = s.scalar(
                select(Job.id).where(Job.kind == kind, Job.status == "queued")
            )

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
        """`priority`: USER first, SCHEDULED next, LOWEST last; a request that joins a live job under `dedupe_key` raises that job's priority to its own."""
        with self.database.session() as s:
            if dedupe_key:
                live = s.scalar(
                    select(Job).where(
                        Job.kind == kind,
                        Job.app_id == app_id,
                        Job.dedupe_key == dedupe_key,
                        Job.status.in_(LIVE),
                    )
                )

                if live is not None:
                    if live.priority < priority:
                        live.priority = priority
                        live.updated_at = now()

                    return live

                for stale in s.scalars(
                    select(Job).where(
                        Job.kind == kind,
                        Job.app_id == app_id,
                        Job.dedupe_key == dedupe_key,
                    )
                ):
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
            s.add(job)
            s.flush()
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

            return job

        with self.database.session() as s:
            s.add(job)
            s.flush()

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
        """One queued job of `kind` under `dedupe_key`, due at `run_after` or sooner: a queued one is brought forward, never pushed back; a running one keeps running and a new one is queued after it."""
        moment = run_after or now()

        with self.database.session() as s:
            queued = s.scalar(
                select(Job).where(
                    Job.kind == kind,
                    Job.app_id == app_id,
                    Job.dedupe_key == dedupe_key,
                    Job.status == "queued",
                )
            )

            if queued is not None:
                if moment < queued.run_after:
                    queued.run_after = moment
                    queued.updated_at = now()
                    self._notify(s)

                return queued

            for other in s.scalars(
                select(Job).where(
                    Job.kind == kind,
                    Job.app_id == app_id,
                    Job.dedupe_key == dedupe_key,
                )
            ):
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
            s.add(job)
            s.flush()
            self._notify(s)

            return job

    def _notify(self, s: DbSession) -> None:
        """Wake listening workers; PostgreSQL only, a no-op elsewhere, and never a reason for the enqueue to fail."""
        if self.database.dialect != "postgresql":
            return

        try:
            s.execute(text(f"NOTIFY {CHANNEL}"))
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
            query = (
                select(Job)
                .where(Job.app_id == app_id)
                .order_by(Job.created_at.desc())
                .offset(offset)
                .limit(limit)
            )

            if kind:
                query = query.where(Job.kind == kind)

            if kinds:
                query = query.where(Job.kind.in_(kinds))

            return list(s.scalars(query))

    def count_for_app(
        self, app_id: str, kind: str | None = None, kinds: list[str] | None = None
    ) -> int:
        with self.database.session() as s:
            query = select(func.count()).select_from(Job).where(Job.app_id == app_id)

            if kind:
                query = query.where(Job.kind == kind)

            if kinds:
                query = query.where(Job.kind.in_(kinds))

            return int(s.scalar(query) or 0)

    def live_deploy(self, app_id: str, stage: str) -> Job | None:
        """The deploy (or preflight) of the app still queued or running for `stage` — one at a time per environment."""
        with self.database.session() as s:
            for job in s.scalars(
                select(Job).where(
                    Job.kind.in_(DEPLOYING),
                    Job.app_id == app_id,
                    Job.status.in_(LIVE),
                )
            ):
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
            for job in s.scalars(
                select(Job).where(
                    Job.app_id == app_id, Job.status == "running", Job.id != id
                )
            ):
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
            rows = s.scalars(
                select(Job).where(
                    Job.kind == Kind.DESTROY_PROJECT,
                    Job.organization_id.in_(organization_ids),
                    Job.status.in_(LIVE),
                )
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
            query = (
                select(Job)
                .where(Job.status == "queued", Job.run_after <= moment)
                .order_by(Job.priority.desc(), Job.created_at)
                .limit(1)
            )

            if kinds:
                query = query.where(Job.kind.in_(kinds))

            if org_cap:
                full = (
                    select(Job.organization_id)
                    .where(busy(), Job.organization_id.is_not(None))
                    .group_by(Job.organization_id)
                    .having(func.count() >= org_cap)
                )
                query = query.where(
                    or_(Job.organization_id.is_(None), Job.organization_id.not_in(full))
                )

            if self.database.dialect == "postgresql":
                query = query.with_for_update(skip_locked=True)

            job = s.scalar(query)

            if job is None:
                return None

            taken = s.execute(
                update(Job)
                .where(Job.id == job.id, Job.status == "queued")
                .values(
                    status="running",
                    locked_at=moment,
                    locked_by=worker,
                    attempts=Job.attempts + 1,
                    updated_at=moment,
                )
            ).rowcount

            if not taken:
                return None

            s.refresh(job)

            return job

    def touch(self, id: str, worker: str) -> None:
        """The worker still holds job `id`: its lock moves to now, so `reap` leaves a long job alone."""
        moment = now()

        with self.database.session() as s:
            s.execute(
                update(Job)
                .where(Job.id == id, Job.status == "running", Job.locked_by == worker)
                .values(locked_at=moment, updated_at=moment)
            )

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
        dead = select(Worker.name).where(Worker.last_seen < moment - DEAD_AFTER)
        query = select(Job).where(
            Job.status == "running",
            or_(Job.locked_at < moment - STALE_AFTER, Job.locked_by.in_(dead)),
        )

        if self.database.dialect == "postgresql":
            query = query.with_for_update(skip_locked=True)

        with self.database.session() as s:
            lost = list(s.scalars(query))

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
            rows = s.execute(
                select(Deployment, Job.error)
                .join(Job, Job.id == Deployment.job_id)
                .where(
                    Deployment.status.in_(("queued", "running")),
                    Job.status == "failed",
                )
            ).all()

            for row, error in rows:
                row.status = "failure"
                row.error = (error or "the job failed")[:4000]
                row.finished_at = moment

            return len(rows)

    def _lost(self, s: DbSession, job: Job, moment: datetime) -> None:
        payload = loads(job.payload)
        body = payload.get("body") if isinstance(payload.get("body"), dict) else {}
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
        s.execute(
            update(Deployment)
            .where(
                Deployment.job_id == job_id,
                Deployment.status.in_(("queued", "running")),
            )
            .values(status="failure", error=error[:4000], finished_at=moment)
        )

    def live_kinds(self) -> set[str]:
        return Workers(self.database).live_kinds()

    def depth(self, organization_id: str | None = None) -> dict[str, dict[str, Any]]:
        """Per job kind: queued and running counts and the oldest queued wait, for one organization or all."""
        out: dict[str, dict[str, Any]] = {}
        query = (
            select(Job.kind, Job.status, func.count(), func.min(Job.run_after))
            .where(Job.status.in_(LIVE))
            .group_by(Job.kind, Job.status)
        )

        if organization_id is not None:
            query = query.where(Job.organization_id == organization_id)

        with self.database.session() as s:
            for kind, status, count, oldest in s.execute(query):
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
            running = int(
                s.scalar(select(func.count()).select_from(Job).where(busy())) or 0
            )
            mine = (
                int(
                    s.scalar(
                        select(func.count())
                        .select_from(Job)
                        .where(busy(), Job.organization_id == job.organization_id)
                    )
                    or 0
                )
                if job.organization_id
                else 0
            )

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
        body = payload.get("body") if isinstance(payload.get("body"), dict) else {}

        return {
            "id": job.id,
            "kind": job.kind,
            "status": job.status,
            "app_id": job.app_id,
            "attempts": job.attempts,
            "stage": body.get("stage"),
            "dry_run": body.get("dry_run"),
            "version": body.get("version"),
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


def busy() -> Any:
    """A running job that holds a worker slot: one that only follows a run it dispatched waits on the CI, not on the worker."""
    return (Job.status == "running") & ~func.coalesce(Job.payload, "").contains(
        FOLLOWING
    )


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
