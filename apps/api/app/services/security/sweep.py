"""The daily sweep: every app gets a `security_scan` job at the lowest priority; the sweep schedules the next one."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import select

from app.core.db.database import Database
from app.core.db.models import App, Job, Project
from app.core.shared.clock import now
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import LOWEST, USER

SWEEP_EVERY = timedelta(days=1)


def scan_payload(organization_id: str, app: App) -> dict[str, Any]:
    return {
        "path": f"projects/{app.project_id}/security/scan",
        "method": "POST",
        "body": {},
        "registry_id": app.registry_id,
        "organization_id": organization_id,
        "project_id": app.project_id,
        "app_id": app.id,
    }


def queue_scans(
    queue: Any,
    organization_id: str,
    apps: list[App],
    priority: int = USER,
    user_id: str | None = None,
) -> list[str]:
    """One `security_scan` per app; a scan already waiting for the app is joined, and raised to `priority`."""
    return [
        queue.enqueue(
            Kind.SECURITY_SCAN,
            {**scan_payload(organization_id, app), "user_id": user_id},
            organization_id=organization_id,
            app_id=app.id,
            dedupe_key=Kind.SECURITY_SCAN,
            priority=priority,
        ).id
        for app in apps
    ]


class SecuritySweep:
    def __init__(self, database: Database, queue: Any) -> None:
        self.database = database
        self.queue = queue

    def schedule(self, after: timedelta = SWEEP_EVERY) -> None:
        """Queue the next sweep unless one is already waiting."""
        with self.database.session() as s:
            waiting = s.scalar(
                select(Job.id).where(
                    Job.kind == Kind.SECURITY_SWEEP, Job.status == "queued"
                )
            )

        if waiting is None:
            self.queue.enqueue(
                Kind.SECURITY_SWEEP, {}, run_after=now() + after, priority=LOWEST
            )

    def run(self) -> dict[str, int]:
        self.schedule()

        with self.database.session() as s:
            rows = list(
                s.execute(
                    select(App, Project.organization_id).join(
                        Project, Project.id == App.project_id
                    )
                )
            )

        by_org: dict[str, list[App]] = {}

        for app, organization_id in rows:
            by_org.setdefault(organization_id, []).append(app)

        queued = sum(
            len(queue_scans(self.queue, org, apps, priority=LOWEST))
            for org, apps in by_org.items()
        )

        return {"apps": queued}
