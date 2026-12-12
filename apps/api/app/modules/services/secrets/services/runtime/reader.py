"""Reads the secrets a runtime token reaches, in its scope only, through the backend each value was written to. Every read is logged; a failed one keeps its reason, never the value."""

from __future__ import annotations

from dataclasses import dataclass, field

from action_platform.core.secrets import SecretBackend, SecretRef
from app.core.errors import NotFound
from app.modules.services.secrets.models import RuntimeToken, ScopeState, SecretScope
from app.modules.services.secrets.repositories import SecretStore
from app.modules.services.secrets.services.catalog import SecretAudit
from app.modules.services.secrets.services.connections import (
    BackendFactory,
    ConnectionsService,
)
from app.shared.db import DbSession


@dataclass
class RuntimeRead:
    """The values read, by scope row, and why the first failed read failed; `error` is empty when every read worked."""

    values: list[tuple[SecretScope, str]] = field(default_factory=list)
    error: str = ""


class RuntimeReader:
    def __init__(self, db: DbSession, factory: BackendFactory) -> None:
        self.store = SecretStore(db)
        self.audit = SecretAudit(db)
        self.factory = factory
        self.connections = ConnectionsService(db, factory)

    def all(self, token: RuntimeToken) -> RuntimeRead:
        return self._read(token, self.store.applied_in(token.app_id, token.scope))

    def one(self, token: RuntimeToken, name: str) -> RuntimeRead:
        rows = self.store.applied_in(token.app_id, token.scope, name)

        if not rows:
            raise NotFound(f"no secret {name} applied to scope {token.scope}")

        return self._read(token, rows)

    def _read(self, token: RuntimeToken, rows: list[SecretScope]) -> RuntimeRead:
        found = RuntimeRead()
        opened: dict[str, SecretBackend] = {}

        for row in rows:
            try:
                value = self._backend(token, row, opened).get(
                    SecretRef(row.app_id, row.scope, row.name)
                )
            except Exception as e:
                why = f"could not read {row.name} in {row.scope}: {type(e).__name__}"
                self.audit.read(token, row, ScopeState.FAILED, why)
                found.error = found.error or why

                continue

            self.audit.read(token, row, ScopeState.APPLIED)
            found.values.append((row, value))

        return found

    def _backend(
        self, token: RuntimeToken, row: SecretScope, opened: dict[str, SecretBackend]
    ) -> SecretBackend:
        connection = (
            self.connections.find(token.organization_id, row.connection_id)
            if row.connection_id is not None
            else None
        )

        if connection is None:
            raise LookupError("the connection holding the value is gone")

        if connection.id not in opened:
            opened[connection.id] = self.factory.open(connection)

        return opened[connection.id]
