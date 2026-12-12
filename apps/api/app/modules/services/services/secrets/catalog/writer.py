"""Writes and erases a secret's value scope by scope through a connection's backend: each scope ends `applied` or `failed` on its own and is logged, nothing raises once a backend changed, and errors are redacted of the value."""

from __future__ import annotations

from collections.abc import Iterable

from action_platform.core.secrets import SecretBackend, SecretRef
from action_platform.core.security.redact import redact
from app.modules.services.models.secrets import (
    ScopeState,
    Secret,
    SecretConnection,
    SecretScope,
)
from app.modules.services.repositories.secrets import SecretStore
from app.modules.services.services.secrets.catalog.audit import Action, SecretAudit
from app.modules.services.services.secrets.connections import (
    BackendFactory,
    ConnectionsService,
)
from app.modules.services.services.secrets.errors import BackendUnavailable


def ref_of(row: SecretScope) -> SecretRef:
    return SecretRef(row.app_id, row.scope, row.name)


def failure(error: Exception, value: str) -> str:
    return redact(f"{type(error).__name__}: {error}", (value,))


class ScopeWriter:
    def __init__(
        self,
        store: SecretStore,
        audit: SecretAudit,
        factory: BackendFactory,
        connections: ConnectionsService,
    ) -> None:
        self.store = store
        self.audit = audit
        self.factory = factory
        self.connections = connections

    def where(self, secret: Secret, row: SecretScope) -> SecretConnection | None:
        """The connection the scope's value was written through, None when it never was."""
        if row.connection_id is None:
            return None

        return self.connections.find(secret.organization_id, row.connection_id)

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

    def erase(self, secret: Secret, row: SecretScope) -> str | None:
        """Remove the scope's value where it was written; the reason when the backend refused, None once it is gone."""
        connection = self.where(secret, row)

        if connection is None:
            return None

        try:
            self.factory.open(connection).delete(ref_of(row))
        except Exception as e:
            return f"could not delete {row.name} in {row.scope}: {type(e).__name__}"

        return None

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

        left = self._moved(secret, row, connection)
        self.store.mark(row, ScopeState.APPLIED, secret.version, connection.id)
        self.audit.record(
            secret, action, ScopeState.APPLIED, actor, row.scope, left or ""
        )

    def _moved(
        self, secret: Secret, row: SecretScope, connection: SecretConnection
    ) -> str | None:
        """Erase the copy a previous default connection still holds once the value moved to `connection`."""
        if row.connection_id in (None, connection.id):
            return None

        return self.erase(secret, row)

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
