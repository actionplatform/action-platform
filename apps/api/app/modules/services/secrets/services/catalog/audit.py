"""The secrets access log: one line per write to a secret, never its value."""

from __future__ import annotations

from enum import StrEnum

from app.modules.services.secrets.models import Secret, SecretAccessLog
from app.modules.services.secrets.repositories import AccessLogStore
from app.shared.db import DbSession


class Action(StrEnum):
    CREATED = "created"
    UPDATED = "updated"
    RETRIED = "retried"
    DELETED = "deleted"


class SecretAudit:
    def __init__(self, db: DbSession) -> None:
        self.store = AccessLogStore(db)

    def record(
        self,
        secret: Secret,
        action: Action,
        outcome: str,
        actor: str | None,
        scope: str = "",
        detail: str = "",
    ) -> SecretAccessLog:
        return self.store.add(
            organization_id=secret.organization_id,
            app_id=secret.app_id,
            secret_id=secret.id,
            name=secret.name,
            scope=scope,
            action=action.value,
            outcome=outcome,
            version=secret.version,
            actor_id=actor,
            detail=detail,
        )

    def of_app(self, app_id: str, limit: int) -> list[SecretAccessLog]:
        return self.store.of_app(app_id, limit)
