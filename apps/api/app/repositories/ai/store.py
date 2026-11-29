from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session as DbSession

from app.core.db.models import AiSettings, AiUsage
from app.core.shared.clock import now


def month_of(moment: Any = None) -> str:
    return (moment or now()).strftime("%Y-%m")


class AiStore:
    """The `ai_settings` row of an organization, its key sealed by `sealer`, and its `ai_usage` per month."""

    def __init__(self, db: DbSession, sealer: Any) -> None:
        self.db = db
        self.sealer = sealer

    def of(self, organization_id: str) -> AiSettings | None:
        return self.db.get(AiSettings, organization_id)

    def row(self, organization_id: str) -> AiSettings:
        found = self.of(organization_id)

        if found is None:
            found = AiSettings(
                organization_id=organization_id,
                enabled=False,
                provider="xai",
                model="",
                mode="ci",
                monthly_token_limit=0,
            )
            self.db.add(found)

        return found

    def save(
        self,
        organization_id: str,
        actor: str,
        enabled: bool,
        provider: str,
        model: str,
        monthly_token_limit: int,
        key: str | None = None,
        mode: str | None = None,
    ) -> AiSettings:
        found = self.row(organization_id)
        found.enabled = enabled
        found.provider = provider
        found.model = model
        found.monthly_token_limit = monthly_token_limit

        if mode is not None:
            found.mode = mode

        if key is not None:
            found.key_encrypted = self.sealer.seal(key)
            found.key_hint = key[-4:]

        found.updated_by = actor
        found.updated_at = now()
        self.db.flush()

        return found

    def clear_key(self, organization_id: str, actor: str) -> AiSettings:
        found = self.row(organization_id)
        found.key_encrypted = None
        found.key_hint = None
        found.enabled = False
        found.updated_by = actor
        found.updated_at = now()
        self.db.flush()

        return found

    def key_of(self, organization_id: str) -> str | None:
        found = self.of(organization_id)

        if found is None or not found.key_encrypted or self.sealer is None:
            return None

        return self.sealer.open(found.key_encrypted)

    def usage(self, organization_id: str, month: str | None = None) -> AiUsage | None:
        return self.db.get(AiUsage, (organization_id, month or month_of()))

    def add_usage(
        self, organization_id: str, input_tokens: int, output_tokens: int
    ) -> AiUsage:
        month = month_of()
        found = self.db.get(AiUsage, (organization_id, month))

        if found is None:
            found = AiUsage(
                organization_id=organization_id,
                month=month,
                input_tokens=0,
                output_tokens=0,
                calls=0,
            )
            self.db.add(found)

        found.input_tokens += input_tokens
        found.output_tokens += output_tokens
        found.calls += 1
        self.db.flush()

        return found
