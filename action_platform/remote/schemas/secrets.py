"""An app's secrets, its runtime tokens and the organization's secret connections. No model has a field for a value; only the issued runtime token carries the token, once."""

from __future__ import annotations

from datetime import datetime

from action_platform.remote.schemas.base import MaybeUtcDateTime, Open, UtcDateTime


class SecretScopeRow(Open):
    """`state` is `pending`, `applied` or `failed`; `version` the secret's version the scope holds."""

    scope: str
    state: str
    version: int
    error: str
    updated_at: UtcDateTime


class SecretRow(Open):
    id: str
    name: str
    version: int
    scopes: list[SecretScopeRow]
    created_by: str | None = None
    updated_by: str | None = None
    created_at: UtcDateTime
    updated_at: UtcDateTime


class Secrets(Open):
    items: list[SecretRow]


class SecretDeleted(Open):
    deleted: str


class SecretAccessRow(Open):
    id: str
    secret_id: str | None = None
    name: str
    scope: str
    action: str
    outcome: str
    version: int | None = None
    actor_id: str | None = None
    detail: str
    created_at: UtcDateTime


class SecretAccessLog(Open):
    items: list[SecretAccessRow]


class SecretBackendRow(Open):
    slug: str
    name: str
    package: str


class SecretConnectionRow(Open):
    id: str
    plugin: str
    name: str
    account: str
    region: str
    role: str
    options: dict[str, str]
    is_default: bool
    state: str
    detail: str
    checked_at: MaybeUtcDateTime = None
    created_at: UtcDateTime
    updated_at: UtcDateTime


class SecretConnections(Open):
    items: list[SecretConnectionRow]
    backends: list[SecretBackendRow]


class RuntimeTokenRow(Open):
    """Reads the app's secrets in `scope` only; `prefix` names it, `revoked_at` ends it, and so does `expires_at` when set; `allowed_cidrs` limits where it is read from."""

    id: str
    name: str
    scope: str
    prefix: str
    created_by: str | None = None
    created_at: UtcDateTime
    last_used_at: datetime | None = None
    last_address: str | None = None
    expires_at: datetime | None = None
    allowed_cidrs: list[str] = []
    revoked_at: datetime | None = None


class RuntimeTokenIssued(RuntimeTokenRow):
    """`token` is answered here only: the platform keeps its digest."""

    token: str


class RuntimeTokens(Open):
    items: list[RuntimeTokenRow]


class RuntimeTokenRevoked(Open):
    revoked: str


class SecretPolicy(Open):
    """The longest a runtime token issued in the organization may live; None when tokens live until revoked."""

    runtime_token_max_days: int | None = None
    updated_by: str | None = None
    updated_at: datetime | None = None
