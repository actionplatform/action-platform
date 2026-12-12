from __future__ import annotations

from sqlalchemy import func, select, update

from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.modules.services.models.secrets import SecretConnection, SecretScope
from app.shared.db import DbSession


class ConnectionStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def of_organization(self, organization_id: str) -> list[SecretConnection]:
        return list(
            self.db.scalars(
                select(SecretConnection)
                .where(SecretConnection.organization_id == organization_id)
                .order_by(SecretConnection.is_default.desc(), SecretConnection.name)
            )
        )

    def get(self, organization_id: str, connection_id: str) -> SecretConnection | None:
        row = self.db.get(SecretConnection, connection_id)

        return (
            row if row is not None and row.organization_id == organization_id else None
        )

    def default_of(self, organization_id: str) -> SecretConnection | None:
        return self.db.scalar(
            select(SecretConnection).where(
                SecretConnection.organization_id == organization_id,
                SecretConnection.is_default.is_(True),
            )
        )

    def add(self, organization_id: str, created_by: str | None) -> SecretConnection:
        row = SecretConnection(
            id=new_id(),
            organization_id=organization_id,
            created_by=created_by,
            created_at=now(),
        )
        self.db.add(row)

        return row

    def save(self, row: SecretConnection) -> SecretConnection:
        row.updated_at = now()
        self.db.flush()

        return row

    def make_default(self, row: SecretConnection) -> SecretConnection:
        self.db.execute(
            update(SecretConnection)
            .where(
                SecretConnection.organization_id == row.organization_id,
                SecretConnection.id != row.id,
            )
            .values(is_default=False)
        )
        row.is_default = True

        return self.save(row)

    def holds_values(self, connection_id: str) -> bool:
        """Whether a scope's value was written through the connection."""
        count = self.db.scalar(
            select(func.count())
            .select_from(SecretScope)
            .where(SecretScope.connection_id == connection_id)
        )

        return bool(count)

    def delete(self, row: SecretConnection) -> None:
        self.db.delete(row)
        self.db.flush()
