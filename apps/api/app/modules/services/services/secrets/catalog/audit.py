"""The secrets access log: one line per write to a secret and per runtime read, never its value."""

from __future__ import annotations

from enum import StrEnum

from app.modules.services.models.secrets import (
    RuntimeToken,
    Secret,
    SecretAccessLog,
    SecretScope,
)
from app.modules.services.repositories.secrets import AccessLogStore
from app.shared.db import DbSession


class Action(StrEnum):
    CREATED = "created"
    UPDATED = "updated"
    RETRIED = "retried"
    DELETED = "deleted"
    READ = "read"
    REFUSED = "refused"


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

    def read(
        self, token: RuntimeToken, row: SecretScope, outcome: str, detail: str = ""
    ) -> SecretAccessLog:
        """A runtime read of `row` with `token`, named in `detail` by its prefix."""
        return self.store.add(
            organization_id=token.organization_id,
            app_id=row.app_id,
            secret_id=row.secret_id,
            name=row.name,
            scope=row.scope,
            action=Action.READ.value,
            outcome=outcome,
            version=row.version,
            actor_id=None,
            detail=" ".join(part for part in (f"token {token.prefix}", detail) if part),
        )

    def refused(self, token: RuntimeToken, address: str) -> SecretAccessLog:
        """A runtime read with `token` from `address`, outside the token's networks."""
        return self.store.add(
            organization_id=token.organization_id,
            app_id=token.app_id,
            secret_id=None,
            name="",
            scope=token.scope,
            action=Action.REFUSED.value,
            outcome="failed",
            version=None,
            actor_id=None,
            detail=f"token {token.prefix} from {address}: outside its allowed networks",
        )

    def of_app(self, app_id: str, limit: int) -> list[SecretAccessLog]:
        return self.store.of_app(app_id, limit)
