"""An app's secrets: register one on one or several scopes, overwrite it, retry a scope that failed, delete it. Values go to the default connection's backend and never come back."""

from __future__ import annotations

from collections.abc import Iterable

from app.core.errors import NotFound, Unprocessable
from app.modules.services.models.secrets import (
    ScopeState,
    Secret,
    SecretAccessLog,
    SecretScope,
)
from app.modules.services.repositories.secrets import SecretStore
from app.modules.services.schemas.secrets import SecretRequest, SecretWrite
from app.modules.services.services.secrets.catalog.audit import Action, SecretAudit
from app.modules.services.services.secrets.catalog.writer import ScopeWriter
from app.modules.services.services.secrets.connections import (
    BackendFactory,
    ConnectionsService,
)
from app.modules.services.services.secrets.errors import ScopesOverlap
from app.shared.db import DbSession


class SecretsCatalog:
    def __init__(self, db: DbSession, factory: BackendFactory) -> None:
        self.store = SecretStore(db)
        self.audit = SecretAudit(db)
        self.connections = ConnectionsService(db, factory)
        self.writer = ScopeWriter(self.store, self.audit, factory, self.connections)

    def of_app(self, app_id: str) -> list[tuple[Secret, list[SecretScope]]]:
        rows = self.store.of_app(app_id)
        scopes = self.store.scopes_of(row.id for row in rows)

        return [(row, scopes[row.id]) for row in rows]

    def get(self, app_id: str, secret_id: str) -> tuple[Secret, list[SecretScope]]:
        row = self.store.get(app_id, secret_id)

        if row is None:
            raise NotFound("secret not found")

        return row, self.store.scopes_of([row.id])[row.id]

    def count(self, app_id: str) -> int:
        return self.store.count_of_app(app_id)

    def create(
        self, organization_id: str, app_id: str, body: SecretRequest, actor: str | None
    ) -> tuple[Secret, list[SecretScope]]:
        connection = self.connections.default(organization_id)
        scopes = self._checked(app_id, body.name, body.scopes, None)
        secret = self.store.add(organization_id, app_id, body.name, actor)
        rows = [self.store.add_scope(secret, scope) for scope in scopes]
        self.writer.write(
            secret,
            rows,
            body.value.get_secret_value(),
            connection,
            actor,
            Action.CREATED,
        )

        return self.get(app_id, secret.id)

    def overwrite(
        self, app_id: str, secret_id: str, body: SecretWrite, actor: str | None
    ) -> tuple[Secret, list[SecretScope]]:
        """A new version everywhere the secret is applied; `scopes`, when sent, replaces where: a scope left out loses its value, or stays `failed` with the reason when the backend refuses to remove it."""
        secret, rows = self.get(app_id, secret_id)
        connection = self.connections.default(secret.organization_id)
        wanted = (
            self._checked(app_id, secret.name, body.scopes, secret.id)
            if body.scopes is not None
            else [row.scope for row in rows]
        )

        for row in rows:
            if row.scope not in wanted:
                self._remove(secret, row, actor, Action.UPDATED)

        kept = {row.scope: row for row in rows if row.scope in wanted}
        targets = [kept.get(s) or self.store.add_scope(secret, s) for s in wanted]
        self.store.bump(secret, actor)
        self.writer.write(
            secret,
            targets,
            body.value.get_secret_value(),
            connection,
            actor,
            Action.UPDATED,
        )

        return self.get(app_id, secret.id)

    def retry(
        self,
        app_id: str,
        secret_id: str,
        scope: str,
        value: str | None,
        actor: str | None,
    ) -> tuple[Secret, list[SecretScope]]:
        """Write the scope again: with `value`, that value; without, the one a scope where it was applied holds at the current version."""
        secret, rows = self.get(app_id, secret_id)
        target = next((row for row in rows if row.scope == scope), None)

        if target is None:
            raise NotFound(f"secret {secret.name} is not applied to scope {scope}")

        if target.state == ScopeState.APPLIED and target.version == secret.version:
            return secret, rows

        connection = self.connections.default(secret.organization_id)
        copied = value if value is not None else self._copy(secret, rows)
        self.writer.write(secret, [target], copied, connection, actor, Action.RETRIED)

        return self.get(app_id, secret.id)

    def delete(
        self, app_id: str, secret_id: str, actor: str | None
    ) -> list[SecretScope]:
        """Remove the value from every scope, then the secret; a scope the backend refuses stays `failed` with the secret, and those scopes are answered."""
        secret, rows = self.get(app_id, secret_id)
        left = [
            row for row in rows if not self._remove(secret, row, actor, Action.DELETED)
        ]

        if left:
            return left

        self.audit.record(secret, Action.DELETED, ScopeState.APPLIED, actor)
        self.store.delete(secret)

        return []

    def log(self, app_id: str, limit: int) -> list[SecretAccessLog]:
        return self.audit.of_app(app_id, limit)

    def _checked(
        self, app_id: str, name: str, scopes: Iterable[str], other_than: str | None
    ) -> list[str]:
        wanted = sorted(set(scopes))
        known = self.store.app_scopes(app_id)
        unknown = [s for s in wanted if s not in known]

        if unknown:
            raise Unprocessable(
                f"no scope {', '.join(unknown)} on this app (scopes: {', '.join(sorted(known)) or 'none'})"
            )

        taken = self.store.taken(app_id, name, wanted, other_than)

        if taken:
            raise ScopesOverlap(
                f"another secret named {name} is already applied to {', '.join(taken)}"
            )

        return wanted

    def _remove(
        self, secret: Secret, row: SecretScope, actor: str | None, action: Action
    ) -> bool:
        """Erase the scope's value and drop the scope; False, with the scope `failed` and logged, when the backend refused."""
        why = self.writer.erase(secret, row)

        if why is None:
            self.store.delete_scope(row)

            return True

        self.store.mark(row, ScopeState.FAILED, row.version, row.connection_id, why)
        self.audit.record(secret, action, ScopeState.FAILED, actor, row.scope, why)

        return False

    def _copy(self, secret: Secret, rows: list[SecretScope]) -> str:
        source = next(
            (
                row
                for row in rows
                if row.state == ScopeState.APPLIED and row.version == secret.version
            ),
            None,
        )
        connection = self.writer.where(secret, source) if source is not None else None

        if source is None or connection is None:
            raise Unprocessable(
                f"no scope holds version {secret.version} of {secret.name}: send the value to retry"
            )

        return self.writer.read(source, connection)
