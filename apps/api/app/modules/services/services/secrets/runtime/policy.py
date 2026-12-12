"""An organization's runtime token policy: the longest a token may live, and the expiry a new token gets under it."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.core.errors import Unprocessable
from app.core.shared.clock import now
from app.modules.services.models.secrets import SecretPolicy
from app.modules.services.repositories.secrets import PolicyStore
from app.shared.db import DbSession


class SecretPolicies:
    def __init__(self, db: DbSession) -> None:
        self.store = PolicyStore(db)

    def of(self, organization_id: str) -> SecretPolicy | None:
        return self.store.of(organization_id)

    def put(
        self, organization_id: str, max_days: int | None, actor: str | None
    ) -> SecretPolicy:
        return self.store.put(organization_id, max_days, actor)

    def expiry(self, organization_id: str, days: int | None) -> datetime | None:
        """When a token asked to live `days` days ends: never when neither it nor the organization sets a limit, the organization's maximum when it asks for none or for more."""
        policy = self.store.of(organization_id)
        cap = policy.runtime_token_max_days if policy is not None else None

        if cap is not None and days is not None and days > cap:
            raise Unprocessable(
                f"runtime tokens live at most {cap} days in this organization"
            )

        lifetime = days if days is not None else cap

        return now() + timedelta(days=lifetime) if lifetime is not None else None
