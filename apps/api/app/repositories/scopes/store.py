"""One row per scope of an app."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session as DbSession

from action_platform.core.scopes import ScopeSpec
from app.core.db.models import Scope, ScopeHealth
from app.core.shared.clock import now


class ScopeStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def for_apps(self, app_ids: list[str]) -> list[Scope]:
        if not app_ids:
            return []

        return list(self.db.scalars(select(Scope).where(Scope.app_id.in_(app_ids))))

    def for_app(self, app_id: str) -> list[Scope]:
        return list(
            self.db.scalars(
                select(Scope)
                .where(Scope.app_id == app_id)
                .order_by(Scope.created_at, Scope.name)
            )
        )

    def get(self, app_id: str, name: str) -> Scope | None:
        return self.db.scalar(
            select(Scope).where(Scope.app_id == app_id, Scope.name == name)
        )

    def create(
        self, app_id: str, spec: ScopeSpec, created_by: str | None = None
    ) -> Scope:
        row = Scope(
            id=str(uuid.uuid4()),
            app_id=app_id,
            name=spec.name,
            kind=spec.kind,
            criticality=spec.criticality,
            created_by=created_by,
            created_at=now(),
        )
        self.db.add(row)
        self.db.flush()

        return row

    def update(self, row: Scope, spec: ScopeSpec) -> Scope:
        row.kind = spec.kind
        row.criticality = spec.criticality
        self.db.flush()

        return row

    def set_health_url(self, row: Scope, url: str | None) -> Scope:
        row.health_url = url
        self.db.execute(delete(ScopeHealth).where(ScopeHealth.scope_id == row.id))
        self.db.flush()

        return row

    def delete(self, row: Scope) -> None:
        self.db.execute(delete(ScopeHealth).where(ScopeHealth.scope_id == row.id))
        self.db.delete(row)
        self.db.flush()

    @staticmethod
    def spec_of(row: Scope) -> ScopeSpec:
        return ScopeSpec(name=row.name, kind=row.kind, criticality=row.criticality)

    @staticmethod
    def as_toml(spec: ScopeSpec) -> dict[str, Any]:
        return {"name": spec.name, "kind": spec.kind, "criticality": spec.criticality}
