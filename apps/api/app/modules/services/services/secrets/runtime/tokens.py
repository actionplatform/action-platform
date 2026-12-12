"""An app's runtime tokens: issue one for a scope, list them, revoke one, and find the live token a runtime call presents. The token itself is answered once and kept only as its SHA-256 digest."""

from __future__ import annotations

import hashlib
import secrets

from app.core.errors import NotFound, Unprocessable
from app.core.shared.clock import now
from app.modules.services.models.secrets import RuntimeToken
from app.modules.services.repositories.secrets import (
    RuntimeTokenStore,
    SecretStore,
    TokenAddressStore,
)
from app.modules.services.schemas.secrets import RuntimeTokenRequest
from app.modules.services.services.secrets.catalog import SecretAudit
from app.modules.services.services.secrets.errors import RuntimeTokenInvalid
from app.modules.services.services.secrets.runtime.networks import admits, normalized
from app.modules.services.services.secrets.runtime.policy import SecretPolicies
from app.services.organization.audit import AuditKind, AuditTrail
from app.shared.db import DbSession

TOKEN_PREFIX = "apsr_"
SHOWN = 12


def digest_of(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_token() -> str:
    return TOKEN_PREFIX + secrets.token_urlsafe(32)


def _expired(row: RuntimeToken) -> bool:
    return row.expires_at is not None and row.expires_at <= now()


class RuntimeTokens:
    def __init__(self, db: DbSession) -> None:
        self.store = RuntimeTokenStore(db)
        self.secrets = SecretStore(db)
        self.policies = SecretPolicies(db)
        self.audit = SecretAudit(db)
        self.addresses = TokenAddressStore(db)
        self.trail = AuditTrail(db)

    def of_app(self, app_id: str) -> list[RuntimeToken]:
        return self.store.of_app(app_id)

    def issue(
        self,
        organization_id: str,
        app_id: str,
        body: RuntimeTokenRequest,
        actor: str | None,
    ) -> tuple[RuntimeToken, str]:
        """A new token for `body.scope` and the token itself, which is never answered again; it expires when `body.expires_in_days` or the organization's maximum says."""
        known = self.secrets.app_scopes(app_id)

        if body.scope not in known:
            raise Unprocessable(
                f"no scope {body.scope} on this app (scopes: {', '.join(sorted(known)) or 'none'})"
            )

        expires_at = self.policies.expiry(organization_id, body.expires_in_days)
        allowed = normalized(body.allowed_cidrs)
        token = new_token()
        row = self.store.add(
            organization_id,
            app_id,
            body.scope,
            body.name or body.scope,
            token[:SHOWN],
            digest_of(token),
            actor,
            expires_at,
            allowed,
        )

        return row, token

    def revoke(self, app_id: str, token_id: str) -> RuntimeToken:
        row = self.store.get(app_id, token_id)

        if row is None:
            raise NotFound("runtime token not found")

        return self.store.revoke(row)

    def live(self, token: str) -> RuntimeToken:
        """The unrevoked, unexpired token `token` is."""
        row = self.store.by_digest(digest_of(token)) if token else None

        if row is None or row.revoked_at is not None or _expired(row):
            raise RuntimeTokenInvalid("missing, unknown or revoked runtime token")

        return row

    def used(self, row: RuntimeToken, address: str) -> RuntimeToken:
        """Mark `row` used now from `address`; an address the token was never read from lands in the organization's audit trail."""
        first_use = row.last_address is None

        if self.addresses.seen(row.id, address):
            self.trail.record(
                row.organization_id,
                AuditKind.RUNTIME_TOKEN_NEW_ADDRESS,
                None,
                f"runtime token {row.prefix}",
                token_id=row.id,
                app_id=row.app_id,
                scope=row.scope,
                address=address,
                first_use=first_use,
            )

        return self.store.touch(row, address)

    def admits(self, row: RuntimeToken, address: str) -> bool:
        """Whether a read from `address` may use `row`; a refused one is audited."""
        if admits(row.allowed_cidrs, address):
            return True

        self.audit.refused(row, address)

        return False
