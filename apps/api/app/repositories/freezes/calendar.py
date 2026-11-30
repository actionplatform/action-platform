from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import App, Deployment, Scope
from app.core.db.models.deployments import SHIPPED_STATUSES

PRODUCTION = ("high", "critical")
PRODUCTION_NAMES = ("prod", "production")


@dataclass(frozen=True)
class ShippedDeploy:
    app_id: str
    project_id: str
    version: str
    at: datetime
    criticality: str


class CalendarReads:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def apps_of(self, project_ids: list[str]) -> list[App]:
        if not project_ids:
            return []

        return list(
            self.db.scalars(
                select(App).where(App.project_id.in_(project_ids)).order_by(App.name)
            )
        )

    def production_deploys(
        self,
        project_ids: list[str],
        since: datetime,
        until: datetime,
        app_id: str | None = None,
    ) -> list[ShippedDeploy]:
        """Every deployment that shipped to a production scope of `project_ids` between `since` and `until` (naive UTC), oldest first. A production scope is one of criticality high or critical, or one named prod or production the app keeps no row for."""
        if not project_ids:
            return []

        at = func.coalesce(Deployment.started_at, Deployment.finished_at)
        query = (
            select(
                Deployment.app_id,
                App.project_id,
                Deployment.version,
                at,
                Scope.criticality,
            )
            .join(App, App.id == Deployment.app_id)
            .outerjoin(
                Scope,
                and_(Scope.app_id == Deployment.app_id, Scope.name == Deployment.stage),
            )
            .where(
                App.project_id.in_(project_ids),
                Deployment.status.in_(SHIPPED_STATUSES),
                at >= since,
                at < until,
                or_(
                    Scope.criticality.in_(PRODUCTION),
                    and_(
                        Scope.id.is_(None),
                        func.lower(Deployment.stage).in_(PRODUCTION_NAMES),
                    ),
                ),
            )
            .order_by(at)
        )

        if app_id:
            query = query.where(Deployment.app_id == app_id)

        return [
            ShippedDeploy(app, project, version, moment, criticality or "high")
            for app, project, version, moment, criticality in self.db.execute(query)
        ]
