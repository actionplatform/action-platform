"""The provider an organization's AI calls go to, built from its settings; None when it has not opted in or has no key."""

from __future__ import annotations

import os
from collections.abc import Mapping

from action_platform.abc.ai import AIProvider
from action_platform.providers.ai import DEFAULT_AI_PROVIDER, build_ai_provider
from app.core.errors import Forbidden
from app.repositories.ai import AiStore
from app.services.ai.settings import effective_model

TIMEOUT = 120.0


class ProviderFactory:
    def __init__(self, store: AiStore, env: Mapping[str, str] | None = None) -> None:
        self.store = store
        self.env = os.environ if env is None else env

    def for_organization(self, organization_id: str) -> AIProvider | None:
        row = self.store.of(organization_id)

        if row is None or not row.enabled or not row.key_encrypted:
            return None

        key = self.store.key_of(organization_id)

        if not key:
            return None

        return build_ai_provider(
            row.provider or DEFAULT_AI_PROVIDER,
            api_key=key,
            model=effective_model(row, self.env),
            timeout=float(self.env.get("AP_AI_TIMEOUT") or TIMEOUT),
        )

    def check_budget(self, organization_id: str) -> None:
        """Refuse a call once the organization spent its monthly token limit."""
        row = self.store.of(organization_id)
        limit = row.monthly_token_limit if row else 0

        if not limit:
            return

        used = self.store.usage(organization_id)
        spent = (used.input_tokens + used.output_tokens) if used else 0

        if spent >= limit:
            raise Forbidden(
                f"the organization spent its AI token limit for this month ({spent} of {limit})"
            )
