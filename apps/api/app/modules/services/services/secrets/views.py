"""The answers the secrets routes give, built from rows; only the runtime read has a field for a value, and only the issued token carries the token."""

from __future__ import annotations

from action_platform.core.secrets import BackendCheck
from app.modules.services.models.secrets import (
    RuntimeToken,
    Secret,
    SecretAccessLog,
    SecretConnection,
    SecretPolicy,
    SecretScope,
)
from app.modules.services.schemas.secrets import (
    AccessLogView,
    CheckStep,
    ConnectionTest,
    ConnectionView,
    RuntimeSecret,
    RuntimeSecrets,
    RuntimeTokenIssued,
    RuntimeTokenView,
    SecretPolicyView,
    SecretScopeView,
    SecretView,
)
from app.modules.services.services.secrets.connections import options_of
from app.modules.services.services.secrets.runtime import RuntimeRead
from app.modules.services.services.secrets.runtime.networks import listed


def secret_view(secret: Secret, scopes: list[SecretScope]) -> SecretView:
    return SecretView(
        id=secret.id,
        name=secret.name,
        version=secret.version,
        scopes=[
            SecretScopeView(
                scope=row.scope,
                state=row.state,
                version=row.version,
                error=row.error,
                updated_at=row.updated_at,
            )
            for row in scopes
        ],
        created_by=secret.created_by,
        updated_by=secret.updated_by,
        created_at=secret.created_at,
        updated_at=secret.updated_at,
    )


def connection_view(row: SecretConnection) -> ConnectionView:
    return ConnectionView(
        id=row.id,
        plugin=row.plugin,
        name=row.name,
        account=row.account,
        region=row.region,
        role=row.role,
        options=options_of(row),
        is_default=row.is_default,
        state=row.state,
        detail=row.detail,
        checked_at=row.checked_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def check_view(row: SecretConnection, answer: BackendCheck) -> ConnectionTest:
    return ConnectionTest(
        status=answer.status,
        detail=answer.detail,
        steps=[CheckStep(step=step, ok=ok) for step, ok in answer.steps],
        connection=connection_view(row),
    )


def log_view(row: SecretAccessLog) -> AccessLogView:
    return AccessLogView(
        id=row.id,
        secret_id=row.secret_id,
        name=row.name,
        scope=row.scope,
        action=row.action,
        outcome=row.outcome,
        version=row.version,
        actor_id=row.actor_id,
        detail=row.detail,
        created_at=row.created_at,
    )


def token_view(row: RuntimeToken) -> RuntimeTokenView:
    return RuntimeTokenView(
        id=row.id,
        name=row.name,
        scope=row.scope,
        prefix=row.prefix,
        created_by=row.created_by,
        created_at=row.created_at,
        last_used_at=row.last_used_at,
        last_address=row.last_address,
        expires_at=row.expires_at,
        allowed_cidrs=listed(row.allowed_cidrs),
        revoked_at=row.revoked_at,
    )


def token_issued_view(row: RuntimeToken, token: str) -> RuntimeTokenIssued:
    return RuntimeTokenIssued(**token_view(row).model_dump(), token=token)


def runtime_secrets_view(token: RuntimeToken, read: RuntimeRead) -> RuntimeSecrets:
    return RuntimeSecrets(
        app_id=token.app_id,
        scope=token.scope,
        items=[
            RuntimeSecret(name=row.name, version=row.version, value=value)
            for row, value in read.values
        ],
    )


def policy_view(row: SecretPolicy | None) -> SecretPolicyView:
    if row is None:
        return SecretPolicyView(
            runtime_token_max_days=None, updated_by=None, updated_at=None
        )

    return SecretPolicyView(
        runtime_token_max_days=row.runtime_token_max_days,
        updated_by=row.updated_by,
        updated_at=row.updated_at,
    )
