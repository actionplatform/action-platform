"""The latest health probe result of each scope."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import Scope, ScopeHealth


class ScopeHealthStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def for_scopes(self, scope_ids: list[str]) -> dict[str, ScopeHealth]:
        """scope id → its latest result, for the scopes that have one."""
        if not scope_ids:
            return {}

        return {
            row.scope_id: row
            for row in self.db.scalars(
                select(ScopeHealth).where(ScopeHealth.scope_id.in_(scope_ids))
            )
        }

    def probed(self) -> list[Scope]:
        """Every scope that declares a health check."""
        return list(
            self.db.scalars(
                select(Scope)
                .where(Scope.health_url.is_not(None))
                .order_by(Scope.created_at, Scope.name)
            )
        )

    def declares(self, scope_id: str, url: str) -> bool:
        """Whether the scope still exists and still declares `url`, so a result that came late is dropped."""
        return (
            self.db.scalar(
                select(Scope.id).where(Scope.id == scope_id, Scope.health_url == url)
            )
            is not None
        )

    def record(
        self,
        scope_id: str,
        state: str,
        status_code: int | None,
        latency_ms: int | None,
        detail: str | None,
        at: datetime,
    ) -> ScopeHealth:
        row = self.db.get(ScopeHealth, scope_id)

        if row is None:
            row = ScopeHealth(scope_id=scope_id)
            self.db.add(row)

        row.state = state
        row.status_code = status_code
        row.latency_ms = latency_ms
        row.detail = detail
        row.checked_at = at
        self.db.flush()

        return row

    def forget(self, scope_id: str) -> None:
        self.db.execute(delete(ScopeHealth).where(ScopeHealth.scope_id == scope_id))
        self.db.flush()
