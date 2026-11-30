"""The organization's audit events: written once, read newest first."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import AuditEvent, User
from app.core.shared import people
from app.core.shared.clock import now
from app.core.shared.ids import new_id


class AuditEvents:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def add(
        self,
        organization_id: str,
        kind: str,
        actor_id: str | None,
        subject: str,
        payload: dict[str, Any],
    ) -> AuditEvent:
        """One event, with the actor's name as it reads now so the row still says who after the account goes."""
        actor = self.db.get(User, actor_id) if actor_id else None
        row = AuditEvent(
            id=new_id(),
            organization_id=organization_id,
            kind=kind,
            actor_id=actor_id,
            actor=people.label(actor),
            subject=subject,
            payload=json.dumps(payload, default=str),
            at=now(),
        )
        self.db.add(row)
        self.db.flush()

        return row

    def page_of(
        self, organization_id: str, offset: int, limit: int
    ) -> tuple[list[AuditEvent], int]:
        """Newest first: one page of the organization's events and how many there are."""
        total = self.db.scalar(
            select(func.count())
            .select_from(AuditEvent)
            .where(AuditEvent.organization_id == organization_id)
        )
        rows = self.db.scalars(
            select(AuditEvent)
            .where(AuditEvent.organization_id == organization_id)
            .order_by(AuditEvent.at.desc(), AuditEvent.id.desc())
            .offset(offset)
            .limit(limit)
        )

        return list(rows), int(total or 0)


def payload_of(row: AuditEvent) -> dict[str, Any]:
    try:
        payload = json.loads(row.payload or "{}")
    except ValueError:
        return {}

    return payload if isinstance(payload, dict) else {}
