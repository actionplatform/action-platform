"""The deployments of an app, newest first, and the version each one replaced on its target and scope."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import ScalarSelect, Select, func, or_, select
from sqlalchemy.orm import Session as DbSession, aliased

from app.core.db.models import Deployment, Release
from app.core.db.models.deployments import SHIPPED_STATUSES


class DeploymentHistory:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def shipped(self, app_id: str) -> list[tuple[str, str, str | None]]:
        """(stage, version, release tag) of every shipped deployment of the app with a stage, newest first."""
        return [
            (stage, version, tag)
            for stage, version, tag in self.db.execute(
                select(Deployment.stage, Deployment.version, Release.tag)
                .outerjoin(Release, Release.id == Deployment.release_id)
                .where(
                    Deployment.app_id == app_id,
                    Deployment.status.in_(SHIPPED_STATUSES),
                    Deployment.stage.is_not(None),
                )
                .order_by(Deployment.finished_at.desc(), Deployment.started_at.desc())
            )
            if stage is not None
        ]

    @staticmethod
    def of_app(
        app_id: str, stage: str | None = None, target: str | None = None
    ) -> Select[Deployment]:
        """The app's deployments newest first, of `stage` and `target` when named."""
        query = select(Deployment).where(Deployment.app_id == app_id)

        if stage:
            query = query.where(Deployment.stage == stage)

        if target:
            query = query.where(Deployment.target == target)

        return query.order_by(
            Deployment.started_at.desc().nullslast(),
            Deployment.synced_at.desc(),
        )

    def latest_per_scope(
        self,
        app_id: str,
        stage: str | None = None,
        target: str | None = None,
        shipped: bool = False,
    ) -> list[Deployment]:
        """The newest deployment of each target and scope, of `stage` and `target` when named; only the ones that shipped with `shipped`."""
        query = self.of_app(app_id, stage, target)

        if shipped:
            query = query.where(Deployment.status.in_(SHIPPED_STATUSES))

        rank = (
            func.row_number()
            .over(
                partition_by=(Deployment.target, Deployment.stage),
                order_by=(
                    Deployment.started_at.desc().nullslast(),
                    Deployment.synced_at.desc(),
                ),
            )
            .label("rank")
        )
        ranked = query.add_columns(rank).order_by(None).subquery()
        newest = aliased(Deployment, ranked)

        return list(
            self.db.scalars(
                select(newest)
                .where(ranked.c.rank == 1)
                .order_by(newest.target, newest.stage)
            )
        )

    def recent(self, app_id: str, limit: int) -> list[Deployment]:
        return list(self.db.scalars(self.of_app(app_id).limit(limit)))

    def previous_releases(self, rows: Iterable[Deployment]) -> dict[str, str | None]:
        """deployment id → the version its target and scope served before it: the last success there that started earlier."""
        ids = [row.id for row in rows]

        if not ids:
            return {}

        before = aliased(Deployment)
        version: ScalarSelect[str | None] = (
            select(before.version)
            .where(
                before.app_id == Deployment.app_id,
                before.target == Deployment.target,
                before.stage.is_not_distinct_from(Deployment.stage),
                before.status == "success",
                before.id != Deployment.id,
                or_(
                    Deployment.started_at.is_(None),
                    before.started_at < Deployment.started_at,
                ),
            )
            .order_by(before.started_at.desc())
            .limit(1)
            .correlate(Deployment)
            .scalar_subquery()
        )

        return {
            id: previous
            for id, previous in self.db.execute(
                select(Deployment.id, version).where(Deployment.id.in_(ids))
            )
        }
