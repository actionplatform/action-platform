"""The secrets use cases: connections, the catalog and its access log, runtime tokens and reads, the views the routes answer with and the kind the services registry knows."""

from app.modules.services.services.registry import register_kind
from app.modules.services.services.secrets.catalog import (
    Action,
    SecretAudit,
    SecretsCatalog,
)
from app.modules.services.services.secrets.connections import (
    BackendFactory,
    ConnectionsService,
)
from app.modules.services.services.secrets.errors import (
    BackendUnavailable,
    NoDefaultConnection,
    RuntimeAddressRefused,
    RuntimeRateLimited,
    RuntimeTokenInvalid,
    ScopesOverlap,
)
from app.modules.services.services.secrets.kind import KIND, SECRETS
from app.modules.services.services.secrets.runtime import (
    TOKEN_PREFIX,
    RuntimeRead,
    RuntimeReader,
    RuntimeTokens,
    SecretPolicies,
    digest_of,
)
from app.modules.services.services.secrets.views import (
    check_view,
    connection_view,
    log_view,
    policy_view,
    runtime_secrets_view,
    secret_view,
    token_issued_view,
    token_view,
)

register_kind(SECRETS)

__all__ = [
    "KIND",
    "SECRETS",
    "TOKEN_PREFIX",
    "Action",
    "BackendFactory",
    "BackendUnavailable",
    "ConnectionsService",
    "NoDefaultConnection",
    "RuntimeAddressRefused",
    "RuntimeRateLimited",
    "RuntimeRead",
    "RuntimeReader",
    "RuntimeTokenInvalid",
    "RuntimeTokens",
    "ScopesOverlap",
    "SecretAudit",
    "SecretPolicies",
    "SecretsCatalog",
    "connection_view",
    "log_view",
    "secret_view",
    "check_view",
    "digest_of",
    "policy_view",
    "runtime_secrets_view",
    "token_issued_view",
    "token_view",
]
