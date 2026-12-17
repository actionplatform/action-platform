from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.modules.agents.models import AgentSession, AgentSessionEvent


class EventStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def of(self, session_id: str, limit: int = 200) -> list[AgentSessionEvent]:
        """A session's events, oldest first."""
        return list(
            self.db.scalars(
                select(AgentSessionEvent)
                .where(AgentSessionEvent.session_id == session_id)
                .order_by(AgentSessionEvent.created_at, AgentSessionEvent.id)
                .limit(limit)
            )
        )

    def latest_of_app(
        self, app_id: str, limit: int, actor_id: str | None = None
    ) -> list[tuple[AgentSessionEvent, AgentSession]]:
        """The app's latest session events with their sessions, newest first; `actor_id` keeps the sessions that person opened."""
        query = (
            select(AgentSessionEvent, AgentSession)
            .join(AgentSession, AgentSession.id == AgentSessionEvent.session_id)
            .where(AgentSessionEvent.app_id == app_id)
        )

        if actor_id:
            query = query.where(AgentSession.actor_id == actor_id)

        rows = self.db.execute(
            query.order_by(
                AgentSessionEvent.created_at.desc(), AgentSessionEvent.id
            ).limit(limit)
        )

        return [(event, session) for event, session in rows]

    def add(self, values: dict) -> AgentSessionEvent:
        row = AgentSessionEvent(id=new_id(), created_at=now(), **values)
        self.db.add(row)
        self.db.flush()

        return row
