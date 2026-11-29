"""The deployments of an app, newest first, and the version each one replaced on its target and scope."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import Select, or_, select
from sqlalchemy.orm import Session as DbSession, aliased

from app.core.db.models import Deployment


class DeploymentHistory:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    @staticmethod
    def of_app(app_id: str) -> Select[tuple[Deployment]]:
        return (
            select(Deployment)
            .where(Deployment.app_id == app_id)
            .order_by(
                Deployment.started_at.desc().nullslast(),
                Deployment.synced_at.desc(),
            )
        )

    def previous_releases(self, rows: Iterable[Deployment]) -> dict[str, str | None]:
        """deployment id → the version its target and scope served before it: the last success there that started earlier."""
        ids = [row.id for row in rows]

        if not ids:
            return {}

        before = aliased(Deployment)
        version = (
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
