"""Dashboard and timeline, shaped for the API, with a short cache on the dashboard."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy.orm import Session as DbSession

from app.core.db.models import App, Project
from app.core.errors import Invalid, NotFound
from app.core.shared.cache import TtlCache
from app.core.shared.clock import zone_of
from app.repositories.insights import APP_EVENT_KINDS, Insights

_dashboards: TtlCache[dict[str, Any]] = TtlCache(ttl=30.0, size=256)


class InsightsService:
    def __init__(self, db: DbSession) -> None:
        self.insights = Insights(db)

    def dashboard(
        self,
        organization_id: str,
        project_id: str | None = None,
        app_id: str | None = None,
        fresh: bool = False,
        tz: str | None = None,
        project_ids: Sequence[str] | None = None,
    ) -> dict[str, Any]:
        """The dashboard over the apps of `project_ids` when given — the projects the caller sees."""
        zone = zone_of(tz)
        seen = "*" if project_ids is None else ",".join(sorted(project_ids))
        key = f"{organization_id}:{project_id or ''}:{app_id or ''}:{zone}:{seen}"

        cached = None if fresh else _dashboards.get(key)

        if cached is None:
            cached = self.insights.dashboard(
                organization_id, project_id, app_id, zone, project_ids
            )
            _dashboards.put(key, cached)

        return {
            **cached,
            "in_progress": self.in_progress(
                organization_id, project_id, app_id, project_ids
            ),
        }

    def in_progress(
        self,
        organization_id: str,
        project_id: str | None = None,
        app_id: str | None = None,
        project_ids: Sequence[str] | None = None,
    ) -> list[dict[str, Any]]:
        return self.insights.in_progress(
            organization_id, project_id, app_id, project_ids
        )

    def app_activity(
        self,
        organization_id: str,
        project_id: str,
        app_id: str,
        kind: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        if kind and kind not in APP_EVENT_KINDS:
            raise Invalid(f"kind must be one of {', '.join(APP_EVENT_KINDS)}")

        return self.insights.app_events(
            organization_id,
            project_id,
            app_id,
            (kind,) if kind else APP_EVENT_KINDS,
            max(1, min(int(limit), 100)),
        )

    def project_events(
        self, project: Project, apps: Sequence[App], limit: int = 10
    ) -> list[dict[str, Any]]:
        return self.insights.events_of(project, apps, max(1, min(int(limit), 100)))

    def timeline(self, app_id: str, tag: str) -> dict[str, Any]:
        found = self.insights.timeline(app_id, tag)

        if found is None:
            raise NotFound(f"no release {tag!r} on this app")

        return found
