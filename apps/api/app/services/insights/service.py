"""Dashboard and timeline, shaped for the API, with a short cache on the dashboard."""

from __future__ import annotations

import threading
import time
from collections.abc import Sequence
from typing import Any

from sqlalchemy.orm import Session as DbSession

from app.core.db.models import App, Project
from app.core.errors import Invalid, NotFound
from app.core.shared.clock import zone_of
from app.repositories.insights import APP_EVENT_KINDS, Insights

TTL = 30.0
_cache: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()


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

        with _lock:
            hit = _cache.get(key)

            cached = hit[1] if hit and time.monotonic() - hit[0] < TTL else None

        if cached is None or fresh:
            cached = self.insights.dashboard(
                organization_id, project_id, app_id, zone, project_ids
            )

            with _lock:
                _cache[key] = (time.monotonic(), cached)

        return {
            **cached,
            "in_progress": self.insights.in_progress(
                organization_id, project_id, app_id, project_ids
            ),
        }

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
