from __future__ import annotations

import json
from collections.abc import Collection
from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session as DbSession

from app.modules.live.models import LiveEvent
from app.repositories.base import affected


class EventRows:
    db: DbSession

    def record(
        self,
        organization_id: str,
        type: str,
        ref: str,
        payload: dict[str, Any],
        at: datetime,
        project_id: str | None = None,
        person_id: str | None = None,
        machine_id: str | None = None,
    ) -> LiveEvent:
        row = LiveEvent(
            organization_id=organization_id,
            project_id=project_id,
            person_id=person_id,
            machine_id=machine_id,
            type=type,
            ref=ref,
            payload=json.dumps(payload, separators=(",", ":"), default=str),
            at=at,
        )
        self.db.add(row)
        self.db.flush()

        return row

    def latest_event(self, organization_ids: Collection[str]) -> int:
        if not organization_ids:
            return 0

        return (
            self.db.scalar(
                select(func.max(LiveEvent.id)).where(
                    LiveEvent.organization_id.in_(list(organization_ids))
                )
            )
            or 0
        )

    def first_event_after(
        self, organization_ids: Collection[str], last_id: int
    ) -> LiveEvent | None:
        return self.db.scalars(
            select(LiveEvent)
            .where(
                LiveEvent.organization_id.in_(list(organization_ids)),
                LiveEvent.id > last_id,
            )
            .order_by(LiveEvent.id)
            .limit(1)
        ).one_or_none()

    def count_after(self, organization_ids: Collection[str], last_id: int) -> int:
        return (
            self.db.scalar(
                select(func.count(LiveEvent.id)).where(
                    LiveEvent.organization_id.in_(list(organization_ids)),
                    LiveEvent.id > last_id,
                )
            )
            or 0
        )

    def events_after(
        self, last_id: int, limit: int, organization_ids: Collection[str] | None = None
    ) -> list[LiveEvent]:
        query = select(LiveEvent).where(LiveEvent.id > last_id)

        if organization_ids is not None:
            query = query.where(LiveEvent.organization_id.in_(list(organization_ids)))

        return list(self.db.scalars(query.order_by(LiveEvent.id).limit(limit)))

    def newest_event(self) -> int:
        return self.db.scalar(select(func.max(LiveEvent.id))) or 0

    def oldest_event(self) -> int | None:
        return self.db.scalar(select(func.min(LiveEvent.id)))

    def forget_events(self, before: datetime) -> int:
        return affected(self.db, delete(LiveEvent).where(LiveEvent.at < before))
