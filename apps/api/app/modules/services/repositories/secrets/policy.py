from __future__ import annotations

from app.core.shared.clock import now
from app.modules.services.models.secrets import SecretPolicy
from app.shared.db import DbSession


class PolicyStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def of(self, organization_id: str) -> SecretPolicy | None:
        return self.db.get(SecretPolicy, organization_id)

    def put(
        self, organization_id: str, max_days: int | None, actor: str | None
    ) -> SecretPolicy:
        row = self.of(organization_id)

        if row is None:
            row = SecretPolicy(organization_id=organization_id)
            self.db.add(row)

        row.runtime_token_max_days = max_days
        row.updated_by = actor
        row.updated_at = now()
        self.db.flush()

        return row
