"""The scheduled sync: every minute the apps whose turn came get a `sync` job, sooner the more recently they changed."""

from __future__ import annotations

import random
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import or_, select

from app.core.db.database import Database
from app.core.db.models import App, Job, Project
from app.core.shared.clock import now
from app.repositories.integrations.host_budget import blocked_until, host_key_of
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import LOWEST

SWEEP_EVERY = timedelta(minutes=1)
BATCH = 200
INTERVALS = (
    (timedelta(hours=1), timedelta(minutes=2)),
    (timedelta(days=1), timedelta(minutes=10)),
    (timedelta(days=7), timedelta(hours=1)),
)
COLD = timedelta(hours=6)
NEVER = timedelta(hours=1)
RATE_LIMIT_PAUSE = timedelta(minutes=15)
WEBHOOK_WINDOW = timedelta(days=7)
SAFETY_NET = timedelta(hours=6)


def interval(last_change: datetime | None, at: datetime) -> timedelta:
    if last_change is None:
        return NEVER

    age = at - last_change

    return next((every for within, every in INTERVALS if age < within), COLD)


def webhook_connected(app: App, at: datetime) -> bool:
    return app.last_webhook_at is not None and at - app.last_webhook_at < WEBHOOK_WINDOW


def webhook_seen(app: App, at: datetime) -> None:
    """A delivery just reached the app: the sweep only checks on it again as a safety net."""
    app.last_webhook_at = at
    app.next_sync_at = at + SAFETY_NET


class SyncSweep:
    def __init__(self, database: Database, queue: Any) -> None:
        self.database = database
        self.queue = queue

    def schedule(self, after: timedelta = SWEEP_EVERY) -> None:
        """Queue the next sweep unless one is already waiting."""
        with self.database.session() as s:
            waiting = s.scalar(
                select(Job.id).where(
                    Job.kind == Kind.SYNC_SWEEP, Job.status == "queued"
                )
            )

        if waiting is None:
            self.queue.enqueue(
                Kind.SYNC_SWEEP, {}, run_after=now() + after, priority=LOWEST
            )

    def run(self) -> dict[str, int]:
        self.schedule()
        at = now()

        with self.database.session() as s:
            due = s.execute(
                select(App, Project.organization_id)
                .join(Project, Project.id == App.project_id)
                .where(or_(App.next_sync_at.is_(None), App.next_sync_at <= at))
                .order_by(App.next_sync_at.is_not(None), App.next_sync_at)
                .limit(BATCH)
            ).all()
            wanted = []
            deferred = 0
            blocked: dict[str, datetime | None] = {}

            for app, organization_id in due:
                key = host_key_of(organization_id, app.source_host_id)

                if key not in blocked:
                    blocked[key] = blocked_until(self.database, key, at)

                if blocked[key] is not None:
                    app.next_sync_at = blocked[key] + timedelta(
                        seconds=random.uniform(0, 60)
                    )
                    deferred += 1
                    continue

                every = interval(app.last_change_at, at)

                if webhook_connected(app, at):
                    every = max(every, SAFETY_NET)

                app.next_sync_at = at + every + every * random.uniform(0, 0.1)
                wanted.append((app.id, app.registry_id, organization_id))

            s.commit()

        for app_id, registry_id, organization_id in wanted:
            self.queue.enqueue(
                Kind.SYNC,
                sync_payload(organization_id, app_id, registry_id),
                organization_id=organization_id,
                app_id=app_id,
                dedupe_key="sync",
                priority=LOWEST,
            )

        return {"apps": len(wanted), "deferred": deferred}

    def defer(self, app_id: str, until: datetime) -> None:
        """The host's quota is spent: try this app again once it is back."""
        with self.database.session() as s:
            app = s.get(App, app_id)

            if app is not None:
                app.next_sync_at = until + timedelta(seconds=random.uniform(0, 60))
                s.commit()

    def changed(self, app_id: str) -> None:
        """The app just changed: sync it soon again."""
        at = now()

        with self.database.session() as s:
            app = s.get(App, app_id)

            if app is not None:
                app.last_change_at = at
                app.next_sync_at = at + (
                    SAFETY_NET if webhook_connected(app, at) else interval(at, at)
                )
                s.commit()


def sync_payload(organization_id: str, app_id: str, registry_id: str) -> dict[str, Any]:
    return {
        "path": f"apps/{registry_id}/sync",
        "method": "POST",
        "body": {},
        "registry_id": registry_id,
        "organization_id": organization_id,
        "app_id": app_id,
        "user_id": None,
        "scheduled": True,
    }
