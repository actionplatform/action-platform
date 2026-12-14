from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.core.db import DbSession
from app.core.errors import Conflict, Invalid, NotFound
from app.core.shared.clock import now
from app.modules.agents.models import AgentSession
from app.modules.agents.repositories import SessionStore

OPEN = ("running", "waiting")
CLOSED = ("done", "cancelled", "failed")
STATUSES = (*OPEN, *CLOSED)
MAX_LIMIT = 100


@dataclass(frozen=True)
class Target:
    """The app a session runs on, with the project and organization it belongs to."""

    organization_id: str
    project_id: str
    app_id: str


class SessionsService:
    def __init__(self, db: DbSession) -> None:
        self.store = SessionStore(db)

    def find(
        self,
        app_id: str,
        status: str | None = None,
        actor_id: str | None = None,
        limit: int = 50,
    ) -> list[AgentSession]:
        """The app's sessions, newest first: `status` is one status, `open` or `closed`."""
        return self.store.find(
            app_id, _statuses(status), actor_id, max(1, min(int(limit), MAX_LIMIT))
        )

    def get(self, app_id: str, session_id: str) -> AgentSession:
        row = self.store.get(app_id, session_id)

        if row is None:
            raise NotFound("agent session not found")

        return row

    def create(
        self,
        target: Target,
        values: dict[str, Any],
        actor_id: str | None,
        actor_name: str | None,
    ) -> AgentSession:
        return self.store.create(
            {
                **values,
                "organization_id": target.organization_id,
                "project_id": target.project_id,
                "app_id": target.app_id,
                "actor_id": actor_id,
                "actor_name": actor_name,
                "status": "running",
            }
        )

    def update(self, row: AgentSession, values: dict[str, Any]) -> AgentSession:
        _open(row)

        return self.store.update(row, values)

    def close(
        self, row: AgentSession, status: str, summary: str | None
    ) -> AgentSession:
        _open(row)

        if status not in CLOSED:
            raise Invalid(f"status must be one of {', '.join(CLOSED)}")

        return self.store.update(
            row,
            {"status": status, "summary": summary or None, "closed_at": now()},
        )

    @staticmethod
    def view(row: AgentSession) -> dict[str, Any]:
        return {
            "id": row.id,
            "project_id": row.project_id,
            "app_id": row.app_id,
            "actor_id": row.actor_id,
            "actor_name": row.actor_name,
            "provider": row.provider,
            "model": row.model,
            "issue": row.issue,
            "branch": row.branch,
            "title": row.title,
            "status": row.status,
            "summary": row.summary,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
            "closed_at": row.closed_at,
        }


def _statuses(status: str | None) -> tuple[str, ...]:
    if not status:
        return ()

    if status == "open":
        return OPEN

    if status == "closed":
        return CLOSED

    if status not in STATUSES:
        raise Invalid(f"status must be open, closed or one of {', '.join(STATUSES)}")

    return (status,)


def _open(row: AgentSession) -> None:
    if row.status in CLOSED:
        raise Conflict(f"the agent session is already closed ({row.status})")
