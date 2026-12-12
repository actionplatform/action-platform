"""The answers the secrets routes give, built from rows; no view has a field for a value."""

from __future__ import annotations

from action_platform.core.secrets import BackendCheck
from app.modules.services.secrets.models import (
    Secret,
    SecretAccessLog,
    SecretConnection,
    SecretScope,
)
from app.modules.services.secrets.schemas import (
    AccessLogView,
    CheckStep,
    ConnectionTest,
    ConnectionView,
    SecretScopeView,
    SecretView,
)
from app.modules.services.secrets.services.connections import options_of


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
