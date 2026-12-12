"""What the secrets service refuses beyond the shared service errors."""

from app.core.errors import Conflict, ServiceError


class BackendUnavailable(ServiceError):
    status = 502
    code = "secrets_backend"


class NoDefaultConnection(Conflict):
    code = "secrets_no_connection"


class ScopesOverlap(Conflict):
    code = "secrets_scopes_overlap"


class RuntimeTokenInvalid(ServiceError):
    status = 401
    code = "secrets_runtime_token"


class RuntimeRateLimited(ServiceError):
    status = 429
    code = "secrets_rate_limited"


class RuntimeAddressRefused(ServiceError):
    status = 403
    code = "secrets_address_refused"
