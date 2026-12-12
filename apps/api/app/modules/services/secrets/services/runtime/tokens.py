"""An app's runtime tokens: issue one for a scope, list them, revoke one, and find the live token a runtime call presents. The token itself is answered once and kept only as its SHA-256 digest."""

from __future__ import annotations

import hashlib
import secrets

from app.core.errors import NotFound, Unprocessable
from app.modules.services.secrets.models import RuntimeToken
from app.modules.services.secrets.repositories import RuntimeTokenStore, SecretStore
from app.modules.services.secrets.schemas import RuntimeTokenRequest
from app.modules.services.secrets.services.errors import RuntimeTokenInvalid
from app.shared.db import DbSession

TOKEN_PREFIX = "apsr_"
SHOWN = 12


def digest_of(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_token() -> str:
    return TOKEN_PREFIX + secrets.token_urlsafe(32)


class RuntimeTokens:
    def __init__(self, db: DbSession) -> None:
        self.store = RuntimeTokenStore(db)
        self.secrets = SecretStore(db)

    def of_app(self, app_id: str) -> list[RuntimeToken]:
        return self.store.of_app(app_id)

    def issue(
        self,
        organization_id: str,
        app_id: str,
        body: RuntimeTokenRequest,
        actor: str | None,
    ) -> tuple[RuntimeToken, str]:
        """A new token for `body.scope` and the token itself, which is never answered again."""
        known = self.secrets.app_scopes(app_id)

        if body.scope not in known:
            raise Unprocessable(
                f"no scope {body.scope} on this app (scopes: {', '.join(sorted(known)) or 'none'})"
            )

        token = new_token()
        row = self.store.add(
            organization_id,
            app_id,
            body.scope,
            body.name or body.scope,
            token[:SHOWN],
            digest_of(token),
            actor,
        )

        return row, token

    def revoke(self, app_id: str, token_id: str) -> RuntimeToken:
        row = self.store.get(app_id, token_id)

        if row is None:
            raise NotFound("runtime token not found")

        return self.store.revoke(row)

    def live(self, token: str) -> RuntimeToken:
        """The unrevoked token `token` is, marked as used now."""
        row = self.store.by_digest(digest_of(token)) if token else None

        if row is None or row.revoked_at is not None:
            raise RuntimeTokenInvalid("missing, unknown or revoked runtime token")

        return self.store.touch(row)
