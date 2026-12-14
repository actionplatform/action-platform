from __future__ import annotations

from collections.abc import Collection
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import Project
from app.modules.events.models import PlatformEvent
from app.repositories.base import affected

FORGET_BATCH = 1000


class EventStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def latest(self, organization_ids: Collection[str]) -> int:
        """The newest event id of the organizations, 0 when they have none."""
        if not organization_ids:
            return 0

        found = self.db.scalar(
            select(func.max(PlatformEvent.id)).where(
                PlatformEvent.organization_id.in_(organization_ids)
            )
        )

        return found or 0

    def after(
        self, last_id: int, organization_ids: Collection[str], limit: int
    ) -> list[tuple[PlatformEvent, Project | None]]:
        """The organizations' events after `last_id`, oldest first, with the project each one is on."""
        if not organization_ids:
            return []

        rows = self.db.execute(
            select(PlatformEvent, Project)
            .outerjoin(Project, Project.id == PlatformEvent.project_id)
            .where(
                PlatformEvent.id > last_id,
                PlatformEvent.organization_id.in_(organization_ids),
            )
            .order_by(PlatformEvent.id)
            .limit(limit)
        )

        return [(event, project) for event, project in rows]

    def forget_before(self, before: datetime) -> int:
        """Events deleted: every one created before `before`, in batches."""
        deleted = 0

        while ids := list(
            self.db.scalars(
                select(PlatformEvent.id)
                .where(PlatformEvent.created_at < before)
                .order_by(PlatformEvent.id)
                .limit(FORGET_BATCH)
            )
        ):
            deleted += affected(
                self.db, delete(PlatformEvent).where(PlatformEvent.id.in_(ids))
            )

        return deleted
