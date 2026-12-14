"""The runtime token a deploy hands the app: minted for the app and the scope it ships to, set as AP_RUNTIME_TOKEN with AP_API_URL in the workload's environment, kept only as its digest, and rotated once the next deploy succeeds."""

from __future__ import annotations

from action_platform.runtime.settings import settings
from app.modules.services.models.secrets import RuntimeToken
from app.modules.services.repositories.secrets import RuntimeTokenStore
from app.modules.services.services.registry import DeployGrant
from app.modules.services.services.secrets.runtime.policy import SecretPolicies
from app.modules.services.services.secrets.runtime.tokens import (
    SHOWN,
    digest_of,
    new_token,
)
from app.services.organization.audit import AuditKind, AuditTrail
from app.shared.db import DbSession

TOKEN_ENV = "AP_RUNTIME_TOKEN"
URL_ENV = "AP_API_URL"
NAME = "deploy"


def _audit(db: DbSession, kind: AuditKind, row: RuntimeToken, **payload: str) -> None:
    AuditTrail(db).record(
        row.organization_id,
        kind,
        None,
        f"runtime token {row.prefix}",
        token_id=row.id,
        app_id=row.app_id,
        scope=row.scope,
        **payload,
    )


class DeployTokens:
    """The secrets kind's deploy hook; `kind` names it on the grants it hands."""

    def __init__(self, kind: str) -> None:
        self.kind = kind

    def grant(
        self, db: DbSession, organization_id: str, app_id: str, scope: str
    ) -> DeployGrant:
        token = new_token()
        row = RuntimeTokenStore(db).add(
            organization_id,
            app_id,
            scope,
            NAME,
            token[:SHOWN],
            digest_of(token),
            None,
            SecretPolicies(db).expiry(organization_id, None, default=None),
            "",
            issued_on_deploy=True,
        )
        _audit(db, AuditKind.RUNTIME_TOKEN_ISSUED_ON_DEPLOY, row)

        return DeployGrant(
            kind=self.kind,
            organization_id=organization_id,
            app_id=app_id,
            scope=scope,
            reference=row.id,
            environment={TOKEN_ENV: token, URL_ENV: settings.api.public_url},
        )

    def settle(self, db: DbSession, grant: DeployGrant) -> None:
        store = RuntimeTokenStore(db)

        for row in store.issued_on_deploy(grant.app_id, grant.scope):
            if row.id == grant.reference:
                continue

            store.revoke(row)
            _audit(
                db, AuditKind.RUNTIME_TOKEN_ROTATED, row, replaced_by=grant.reference
            )

    def discard(self, db: DbSession, grant: DeployGrant) -> None:
        store = RuntimeTokenStore(db)
        row = store.get(grant.app_id, grant.reference)

        if row is None:
            return

        store.revoke(row)
        _audit(db, AuditKind.RUNTIME_TOKEN_DISCARDED, row)
