"""An organization's AI settings as the API shows and changes them: the key is write-only, enabling needs one."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from typing import Any

from action_platform.providers.ai import (
    DEFAULT_AI_PROVIDER,
    ai_provider_classes,
)
from app.core.db.models import AiSettings
from app.core.errors import Invalid
from app.repositories.ai import AiStore
from app.repositories.ai.store import month_of

MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,99}$")
CI, SANDBOX = "ci", "sandbox"
MODES = (CI, SANDBOX)


def env_model(env: Mapping[str, str] | None = None) -> str:
    return ((os.environ if env is None else env).get("AP_AI_MODEL") or "").strip()


def effective_model(
    row: AiSettings | None, env: Mapping[str, str] | None = None
) -> str:
    """The model a call uses: the organization's, else `AP_AI_MODEL`, else the provider's default."""
    provider = (row.provider if row else "") or DEFAULT_AI_PROVIDER
    cls = ai_provider_classes().get(provider)

    return (
        (row.model if row else "")
        or env_model(env)
        or (cls.default_model if cls else "")
    )


def mode_of(row: AiSettings | None) -> str:
    """How Fix with AI runs for the organization: `ci` unless it chose `sandbox`."""
    return SANDBOX if row is not None and row.mode == SANDBOX else CI


class AiSettingsService:
    def __init__(self, store: AiStore, env: Mapping[str, str] | None = None) -> None:
        self.store = store
        self.env = env

    @classmethod
    def on(cls, db: Any, sealer: Any) -> AiSettingsService:
        return cls(AiStore(db, sealer))

    def view(self, organization_id: str) -> dict[str, Any]:
        row = self.store.of(organization_id)
        used = self.store.usage(organization_id)
        has_key = bool(row and row.key_encrypted)

        return {
            "enabled": bool(row and row.enabled),
            "available": bool(row and row.enabled and has_key),
            "provider": (row.provider if row else "") or DEFAULT_AI_PROVIDER,
            "model": row.model if row else "",
            "mode": mode_of(row),
            "effective_model": effective_model(row, self.env),
            "has_key": has_key,
            "key_hint": row.key_hint if row and has_key else None,
            "monthly_token_limit": row.monthly_token_limit if row else 0,
            "usage": {
                "month": month_of(),
                "input_tokens": used.input_tokens if used else 0,
                "output_tokens": used.output_tokens if used else 0,
                "calls": used.calls if used else 0,
                "total": (used.input_tokens + used.output_tokens) if used else 0,
            },
            "providers": [
                {
                    "name": name,
                    "models": list(cls.models),
                    "default_model": cls.default_model,
                }
                for name, cls in ai_provider_classes().items()
            ],
            "updated_by": row.updated_by if row else None,
            "updated_at": row.updated_at if row else None,
        }

    def update(
        self,
        organization_id: str,
        actor: str,
        body: Any,
        sandbox_unready: str | None = None,
    ) -> dict[str, Any]:
        """`sandbox_unready` is why no worker's sandbox is ready, None when one is: sandbox mode is chosen only then."""
        mode = getattr(body, "mode", None)

        if mode is not None and mode not in MODES:
            raise Invalid(f"unknown mode: {mode} (available: {', '.join(MODES)})")

        current = self.store.of(organization_id)

        if (
            mode == SANDBOX
            and mode_of(current) != SANDBOX
            and sandbox_unready is not None
        ):
            raise Invalid(f"sandbox mode needs a ready sandbox: {sandbox_unready}")

        provider = (body.provider or DEFAULT_AI_PROVIDER).strip()
        model = (body.model or "").strip()
        key = body.api_key.strip() if body.api_key is not None else None
        kinds = ai_provider_classes()

        if provider not in kinds:
            raise Invalid(
                f"unknown ai provider: {provider} (available: {', '.join(kinds)})"
            )

        if model and not MODEL.match(model):
            raise Invalid(f"not a model id: {model}")

        if key == "":
            raise Invalid("the API key is empty: remove it instead")

        if key is not None and self.store.sealer is None:
            raise Invalid("this platform has no AP_AUTH_SECRET to seal the key with")

        row = self.store.of(organization_id)
        has_key = key is not None or bool(row and row.key_encrypted)

        if body.enabled and not has_key:
            raise Invalid("add an API key before enabling AI")

        self.store.save(
            organization_id,
            actor,
            enabled=bool(body.enabled),
            provider=provider,
            model=model,
            monthly_token_limit=int(body.monthly_token_limit or 0),
            key=key,
            mode=mode,
        )

        return self.view(organization_id)

    def remove_key(self, organization_id: str, actor: str) -> dict[str, Any]:
        self.store.clear_key(organization_id, actor)

        return self.view(organization_id)
