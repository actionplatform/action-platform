from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.modules.agents.models import AgentSession


class SessionStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def find(
        self,
        app_id: str,
        statuses: tuple[str, ...] = (),
        actor_id: str | None = None,
        limit: int = 50,
    ) -> list[AgentSession]:
        """The app's sessions, newest first."""
        query = select(AgentSession).where(AgentSession.app_id == app_id)

        if statuses:
            query = query.where(AgentSession.status.in_(statuses))

        if actor_id:
            query = query.where(AgentSession.actor_id == actor_id)

        return list(
            self.db.scalars(
                query.order_by(AgentSession.created_at.desc(), AgentSession.id).limit(
                    limit
                )
            )
        )

    def get(self, app_id: str, session_id: str) -> AgentSession | None:
        return self.db.scalars(
            select(AgentSession).where(
                AgentSession.app_id == app_id, AgentSession.id == session_id
            )
        ).one_or_none()

    def create(self, values: dict) -> AgentSession:
        moment = now()
        row = AgentSession(id=new_id(), created_at=moment, updated_at=moment, **values)
        self.db.add(row)
        self.db.flush()

        return row

    def update(self, row: AgentSession, values: dict) -> AgentSession:
        for key, value in values.items():
            setattr(row, key, value)

        row.updated_at = now()
        self.db.flush()

        return row
