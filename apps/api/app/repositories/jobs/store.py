"""The `job` table as the queue reads and writes it: deduplication, the claim, the locks a worker refreshes, the jobs a dead worker left, and the counts behind a queued job's wait."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import Deployment, Job, Worker
from app.repositories.base import affected

FOLLOWING = '"dispatched"'
LIVE = ("queued", "running")


class DuplicateJob(Exception):
    """A job whose dedupe key another caller queued first."""


def busy() -> Any:
    """A running job that holds a worker slot: one that only follows a run it dispatched waits on the CI, not on the worker."""
    return (Job.status == "running") & ~func.coalesce(Job.payload, "").contains(
        FOLLOWING
    )


class JobStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def insert(self, job: Job) -> None:
        """Add `job` and flush it; raises DuplicateJob when its dedupe key is already taken."""
        try:
            self.db.add(job)
            self.db.flush()
        except IntegrityError as error:
            raise DuplicateJob from error

    def queued_of_kind(self, kind: str) -> str | None:
        return self.db.scalar(
            select(Job.id).where(Job.kind == kind, Job.status == "queued")
        )

    def any_live(self, kind: str, app_ids: Sequence[str]) -> bool:
        """Whether a job of `kind` is queued or running for any of the apps."""
        if not app_ids:
            return False

        return (
            self.db.scalar(
                select(Job.id)
                .where(
                    Job.kind == kind,
                    Job.app_id.in_(app_ids),
                    Job.status.in_(LIVE),
                )
                .limit(1)
            )
            is not None
        )

    def deduped(
        self,
        kind: str,
        app_id: str | None,
        dedupe_key: str,
        statuses: Sequence[str] | None = None,
    ) -> list[Job]:
        """The jobs of `kind` and the app under `dedupe_key`, only in `statuses` when given."""
        query = select(Job).where(
            Job.kind == kind, Job.app_id == app_id, Job.dedupe_key == dedupe_key
        )

        if statuses is not None:
            query = query.where(Job.status.in_(statuses))

        return list(self.db.scalars(query))

    def notify(self, channel: str) -> None:
        self.db.execute(select(func.pg_notify(channel, "")))

    def of_app(
        self,
        app_id: str,
        limit: int,
        kind: str | None,
        kinds: list[str] | None,
        offset: int,
    ) -> list[Job]:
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

        return list(self.db.scalars(query))

    def count_of_app(
        self, app_id: str, kind: str | None, kinds: list[str] | None
    ) -> int:
        query = select(func.count()).select_from(Job).where(Job.app_id == app_id)

        if kind:
            query = query.where(Job.kind == kind)

        if kinds:
            query = query.where(Job.kind.in_(kinds))

        return int(self.db.scalar(query) or 0)

    def of_kinds(
        self, app_id: str, kinds: Sequence[str], statuses: Sequence[str]
    ) -> list[Job]:
        return list(
            self.db.scalars(
                select(Job).where(
                    Job.kind.in_(kinds),
                    Job.app_id == app_id,
                    Job.status.in_(statuses),
                )
            )
        )

    def running_besides(self, app_id: str, id: str) -> list[Job]:
        return list(
            self.db.scalars(
                select(Job).where(
                    Job.app_id == app_id, Job.status == "running", Job.id != id
                )
            )
        )

    def of_organizations(
        self, kind: str, organization_ids: Sequence[str], statuses: Sequence[str]
    ) -> list[Job]:
        return list(
            self.db.scalars(
                select(Job).where(
                    Job.kind == kind,
                    Job.organization_id.in_(organization_ids),
                    Job.status.in_(statuses),
                )
            )
        )

    def next_due(
        self,
        moment: datetime,
        kinds: list[str] | None,
        org_cap: int | None,
        skip_locked: bool,
    ) -> Job | None:
        """The due queued job of highest priority, then oldest, outside the organizations already running `org_cap` jobs."""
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

        if skip_locked:
            query = query.with_for_update(skip_locked=True)

        return self.db.scalar(query)

    def take(self, id: str, worker: str, moment: datetime) -> bool:
        """Mark the queued job running for `worker`; False when another worker took it first."""
        taken = affected(
            self.db,
            update(Job)
            .where(Job.id == id, Job.status == "queued")
            .values(
                status="running",
                locked_at=moment,
                locked_by=worker,
                attempts=Job.attempts + 1,
                updated_at=moment,
            ),
        )

        return bool(taken)

    def touch(self, id: str, worker: str, moment: datetime) -> None:
        self.db.execute(
            update(Job)
            .where(Job.id == id, Job.status == "running", Job.locked_by == worker)
            .values(locked_at=moment, updated_at=moment)
        )

    def lost(
        self,
        stale_before: datetime,
        dead_before: datetime,
        skip_locked: bool,
    ) -> list[Job]:
        """The running jobs whose lock was not refreshed since `stale_before` or whose worker last beat before `dead_before`."""
        dead = select(Worker.name).where(Worker.last_seen < dead_before)
        query = select(Job).where(
            Job.status == "running",
            or_(Job.locked_at < stale_before, Job.locked_by.in_(dead)),
        )

        if skip_locked:
            query = query.with_for_update(skip_locked=True)

        return list(self.db.scalars(query))

    def unsettled(self) -> list[tuple[Deployment, str | None]]:
        """The deployments still queued or running whose job failed, with the job's error."""
        return [
            (row, error)
            for row, error in self.db.execute(
                select(Deployment, Job.error)
                .join(Job, Job.id == Deployment.job_id)
                .where(
                    Deployment.status.in_(("queued", "running")),
                    Job.status == "failed",
                )
            )
        ]

    def close_deployments(self, job_id: str, error: str, moment: datetime) -> None:
        rows = self.db.scalars(
            select(Deployment).where(
                Deployment.job_id == job_id,
                Deployment.status.in_(("queued", "running")),
            )
        )

        for row in rows:
            row.status = "failure"
            row.error = error[:4000]
            row.finished_at = moment

        self.db.flush()

    def link_run(self, job_id: str, target: str, url: str) -> None:
        """The job's running deployment of `target` links to the run it dispatched."""
        self.db.execute(
            update(Deployment)
            .where(
                Deployment.job_id == job_id,
                Deployment.target == target,
                Deployment.status == "running",
            )
            .values(url=url)
        )

    def depth(
        self, statuses: Sequence[str], organization_id: str | None
    ) -> list[tuple[str, str, int, datetime | None]]:
        """(kind, status, count, earliest run_after) of the jobs in `statuses`."""
        query = (
            select(Job.kind, Job.status, func.count(), func.min(Job.run_after))
            .where(Job.status.in_(statuses))
            .group_by(Job.kind, Job.status)
        )

        if organization_id is not None:
            query = query.where(Job.organization_id == organization_id)

        return [
            (kind, status, int(count), oldest)
            for kind, status, count, oldest in self.db.execute(query)
        ]

    def busy_count(self, organization_id: str | None = None) -> int:
        query = select(func.count()).select_from(Job).where(busy())

        if organization_id is not None:
            query = query.where(Job.organization_id == organization_id)

        return int(self.db.scalar(query) or 0)
