"""The deployment rows of one target of an app: found by the run that made them, compared, and dropped when a sync no longer backs them."""

from __future__ import annotations

from collections.abc import Collection

from sqlalchemy import delete, select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import Deployment, JobLog, Release, Scope
from app.core.db.models.deployments import SHIPPED_STATUSES


class DeploymentRows:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def by_ref(
        self, app_id: str, target: str, executor: str, external_ref: str
    ) -> Deployment | None:
        return self.db.scalar(
            select(Deployment).where(
                Deployment.app_id == app_id,
                Deployment.target == target,
                Deployment.executor == executor,
                Deployment.external_ref == external_ref,
            )
        )

    def shipped_by_platform(
        self, app_id: str, target: str, version: str, stage: str | None
    ) -> bool:
        """Whether the platform itself deployed `version` to the target, in `stage` or in none."""
        query = select(Deployment.id).where(
            Deployment.app_id == app_id,
            Deployment.target == target,
            Deployment.executor == "platform",
            Deployment.version == version,
        )

        if stage is not None:
            query = query.where(
                (Deployment.stage == stage) | Deployment.stage.is_(None)
            )

        return self.db.scalar(query.limit(1)) is not None

    def drop(self, app_id: str, target: str, executor: str, external_ref: str) -> None:
        self.db.execute(
            delete(Deployment).where(
                Deployment.app_id == app_id,
                Deployment.target == target,
                Deployment.executor == executor,
                Deployment.external_ref == external_ref,
            )
        )

    def drop_outside(
        self, app_id: str, target: str, executor: str, stages: Collection[str]
    ) -> None:
        """The rows of the target's runs in a stage outside `stages`."""
        self.db.execute(
            delete(Deployment).where(
                Deployment.app_id == app_id,
                Deployment.target == target,
                Deployment.executor == executor,
                Deployment.stage.is_not(None),
                Deployment.stage.not_in(stages),
            )
        )

    def previous(self, row: Deployment, statuses: Collection[str]) -> Deployment | None:
        """The last deployment of the same target and stage in one of `statuses` that started before `row`."""
        query = select(Deployment).where(
            Deployment.app_id == row.app_id,
            Deployment.target == row.target,
            Deployment.status.in_(statuses),
            Deployment.id != row.id,
            Deployment.stage == row.stage
            if row.stage is not None
            else Deployment.stage.is_(None),
        )

        if row.started_at is not None:
            query = query.where(Deployment.started_at < row.started_at)

        return self.db.scalar(
            query.order_by(Deployment.started_at.desc().nullslast()).limit(1)
        )

    def current(self, app_id: str, target: str, stage: str) -> Deployment | None:
        """The last deployment of the target in `stage` that shipped."""
        return self.db.scalar(
            select(Deployment)
            .where(
                Deployment.app_id == app_id,
                Deployment.target == target,
                Deployment.stage == stage,
                Deployment.status.in_(SHIPPED_STATUSES),
            )
            .order_by(
                Deployment.finished_at.desc().nullslast(),
                Deployment.started_at.desc().nullslast(),
            )
            .limit(1)
        )

    def of_target(
        self, app_id: str, target: str, stage: str | None
    ) -> list[Deployment]:
        return list(
            self.db.scalars(
                select(Deployment).where(
                    Deployment.app_id == app_id,
                    Deployment.target == target,
                    Deployment.stage == stage if stage else Deployment.stage.is_(None),
                )
            )
        )

    def last_log_lines(self, job_id: str, limit: int) -> list[str]:
        return list(
            self.db.scalars(
                select(JobLog.line)
                .where(JobLog.job_id == job_id)
                .order_by(JobLog.seq.desc())
                .limit(limit)
            )
        )

    def releases_of(self, app_id: str, component: str) -> list[Release]:
        """The app's releases of `component` that are not drafts."""
        return list(
            self.db.scalars(
                select(Release).where(
                    Release.app_id == app_id,
                    Release.component == component,
                    Release.draft.is_(False),
                )
            )
        )

    def criticality(self, app_id: str, stage: str) -> str | None:
        return self.db.scalar(
            select(Scope.criticality).where(Scope.app_id == app_id, Scope.name == stage)
        )
