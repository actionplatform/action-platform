from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import func, select

from app.core.db.models.scopes import Scope
from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.modules.services.models.secrets import ScopeState, Secret, SecretScope
from app.shared.db import DbSession


class SecretStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def of_app(self, app_id: str) -> list[Secret]:
        return list(
            self.db.scalars(
                select(Secret)
                .where(Secret.app_id == app_id)
                .order_by(Secret.name, Secret.created_at)
            )
        )

    def get(self, app_id: str, secret_id: str) -> Secret | None:
        row = self.db.get(Secret, secret_id)

        return row if row is not None and row.app_id == app_id else None

    def scopes_of(self, secret_ids: Iterable[str]) -> dict[str, list[SecretScope]]:
        ids = list(secret_ids)
        found: dict[str, list[SecretScope]] = {id: [] for id in ids}

        if not ids:
            return found

        for row in self.db.scalars(
            select(SecretScope)
            .where(SecretScope.secret_id.in_(ids))
            .order_by(SecretScope.scope)
        ):
            found[row.secret_id].append(row)

        return found

    def taken(
        self, app_id: str, name: str, scopes: Iterable[str], other_than: str | None
    ) -> list[str]:
        """Those of `scopes` another secret of the app named `name` is already applied to."""
        query = select(SecretScope.scope).where(
            SecretScope.app_id == app_id,
            SecretScope.name == name,
            SecretScope.scope.in_(list(scopes)),
        )

        if other_than is not None:
            query = query.where(SecretScope.secret_id != other_than)

        return sorted(self.db.scalars(query))

    def applied_in(
        self, app_id: str, scope: str, name: str | None = None
    ) -> list[SecretScope]:
        """The app's secrets whose value is applied to `scope`, by name; only `name` when given."""
        query = select(SecretScope).where(
            SecretScope.app_id == app_id,
            SecretScope.scope == scope,
            SecretScope.state == ScopeState.APPLIED,
        )

        if name is not None:
            query = query.where(SecretScope.name == name)

        return list(self.db.scalars(query.order_by(SecretScope.name)))

    def app_scopes(self, app_id: str) -> set[str]:
        return set(self.db.scalars(select(Scope.name).where(Scope.app_id == app_id)))

    def count_of_app(self, app_id: str) -> int:
        return int(
            self.db.scalar(
                select(func.count()).select_from(Secret).where(Secret.app_id == app_id)
            )
            or 0
        )

    def scope_count_of_app(self, app_id: str) -> int:
        return int(
            self.db.scalar(
                select(func.count(func.distinct(SecretScope.scope))).where(
                    SecretScope.app_id == app_id
                )
            )
            or 0
        )

    def add(
        self, organization_id: str, app_id: str, name: str, actor: str | None
    ) -> Secret:
        row = Secret(
            id=new_id(),
            organization_id=organization_id,
            app_id=app_id,
            name=name,
            version=1,
            created_by=actor,
            updated_by=actor,
            created_at=now(),
            updated_at=now(),
        )
        self.db.add(row)
        self.db.flush()

        return row

    def bump(self, row: Secret, actor: str | None) -> Secret:
        row.version += 1
        row.updated_by = actor
        row.updated_at = now()
        self.db.flush()

        return row

    def add_scope(self, secret: Secret, scope: str) -> SecretScope:
        row = SecretScope(
            id=new_id(),
            secret_id=secret.id,
            app_id=secret.app_id,
            name=secret.name,
            scope=scope,
            state=ScopeState.PENDING,
            version=0,
            error="",
            updated_at=now(),
        )
        self.db.add(row)
        self.db.flush()

        return row

    def mark(
        self,
        row: SecretScope,
        state: ScopeState,
        version: int,
        connection_id: str | None,
        error: str = "",
    ) -> SecretScope:
        row.state = state
        row.version = version
        row.connection_id = connection_id
        row.error = error
        row.updated_at = now()
        self.db.flush()

        return row

    def delete_scope(self, row: SecretScope) -> None:
        self.db.delete(row)
        self.db.flush()

    def delete(self, row: Secret) -> None:
        self.db.delete(row)
        self.db.flush()
