"""Writes a value to each scope of a secret through a connection's backend, one scope at a time: each ends `applied` or `failed` on its own, and each is logged. Errors are redacted of the value."""

from __future__ import annotations

from collections.abc import Iterable

from action_platform.core.secrets import SecretBackend, SecretRef
from action_platform.core.security.redact import redact
from app.modules.services.secrets.models import (
    ScopeState,
    Secret,
    SecretConnection,
    SecretScope,
)
from app.modules.services.secrets.repositories import SecretStore
from app.modules.services.secrets.services.catalog.audit import Action, SecretAudit
from app.modules.services.secrets.services.connections import BackendFactory
from app.modules.services.secrets.services.errors import BackendUnavailable


def ref_of(row: SecretScope) -> SecretRef:
    return SecretRef(row.app_id, row.scope, row.name)


def failure(error: Exception, value: str) -> str:
    return redact(f"{type(error).__name__}: {error}", (value,))


class ScopeWriter:
    def __init__(
        self, store: SecretStore, audit: SecretAudit, factory: BackendFactory
    ) -> None:
        self.store = store
        self.audit = audit
        self.factory = factory

    def write(
        self,
        secret: Secret,
        rows: Iterable[SecretScope],
        value: str,
        connection: SecretConnection,
        actor: str | None,
        action: Action,
    ) -> None:
        backend: SecretBackend | None = None
        why = ""

        try:
            backend = self.factory.open(connection)
        except Exception as e:
            why = failure(e, value)

        for row in rows:
            if backend is None:
                self._failed(secret, row, connection, actor, action, why)

                continue

            self._put(backend, secret, row, value, connection, actor, action)

    def read(self, row: SecretScope, connection: SecretConnection) -> str:
        try:
            return self.factory.open(connection).get(ref_of(row))
        except Exception as e:
            raise BackendUnavailable(
                f"could not read {row.name} in {row.scope}: {type(e).__name__}"
            ) from e

    def erase(self, row: SecretScope, connection: SecretConnection | None) -> None:
        if connection is None:
            return

        try:
            self.factory.open(connection).delete(ref_of(row))
        except Exception as e:
            raise BackendUnavailable(
                f"could not delete {row.name} in {row.scope}: {type(e).__name__}: {e}"
            ) from e

    def _put(
        self,
        backend: SecretBackend,
        secret: Secret,
        row: SecretScope,
        value: str,
        connection: SecretConnection,
        actor: str | None,
        action: Action,
    ) -> None:
        try:
            backend.put(ref_of(row), value)
        except Exception as e:
            self._failed(secret, row, connection, actor, action, failure(e, value))

            return

        self.store.mark(row, ScopeState.APPLIED, secret.version, connection.id)
        self.audit.record(secret, action, ScopeState.APPLIED, actor, row.scope)

    def _failed(
        self,
        secret: Secret,
        row: SecretScope,
        connection: SecretConnection,
        actor: str | None,
        action: Action,
        why: str,
    ) -> None:
        self.store.mark(
            row,
            ScopeState.FAILED,
            secret.version,
            row.connection_id or connection.id,
            why,
        )
        self.audit.record(secret, action, ScopeState.FAILED, actor, row.scope, why)
