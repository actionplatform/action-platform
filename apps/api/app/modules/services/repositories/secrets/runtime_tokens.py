from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.modules.services.models.secrets import RuntimeToken
from app.shared.db import DbSession


class RuntimeTokenStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def of_app(self, app_id: str) -> list[RuntimeToken]:
        return list(
            self.db.scalars(
                select(RuntimeToken)
                .where(RuntimeToken.app_id == app_id)
                .order_by(RuntimeToken.created_at.desc(), RuntimeToken.id.desc())
            )
        )

    def get(self, app_id: str, token_id: str) -> RuntimeToken | None:
        row = self.db.get(RuntimeToken, token_id)

        return row if row is not None and row.app_id == app_id else None

    def by_digest(self, digest: str) -> RuntimeToken | None:
        return self.db.scalar(select(RuntimeToken).where(RuntimeToken.digest == digest))

    def add(
        self,
        organization_id: str,
        app_id: str,
        scope: str,
        name: str,
        prefix: str,
        digest: str,
        actor: str | None,
        expires_at: datetime | None,
        allowed_cidrs: str,
        issued_on_deploy: bool = False,
    ) -> RuntimeToken:
        row = RuntimeToken(
            id=new_id(),
            organization_id=organization_id,
            app_id=app_id,
            scope=scope,
            name=name,
            prefix=prefix,
            digest=digest,
            created_by=actor,
            created_at=now(),
            expires_at=expires_at,
            allowed_cidrs=allowed_cidrs,
            issued_on_deploy=issued_on_deploy,
        )
        self.db.add(row)
        self.db.flush()

        return row

    def issued_on_deploy(self, app_id: str, scope: str) -> list[RuntimeToken]:
        return list(
            self.db.scalars(
                select(RuntimeToken).where(
                    RuntimeToken.app_id == app_id,
                    RuntimeToken.scope == scope,
                    RuntimeToken.issued_on_deploy.is_(True),
                    RuntimeToken.revoked_at.is_(None),
                )
            )
        )

    def revoke(self, row: RuntimeToken) -> RuntimeToken:
        if row.revoked_at is None:
            row.revoked_at = now()
            self.db.flush()

        return row

    def touch(self, row: RuntimeToken, address: str) -> RuntimeToken:
        row.last_used_at = now()
        row.last_address = address
        self.db.flush()

        return row
