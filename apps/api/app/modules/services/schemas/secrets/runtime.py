"""Runtime tokens of an app and what the runtime endpoint answers. The token is shown once, when issued; a value is answered only by the runtime read."""

from pydantic import BaseModel, Field

from app.schemas.common import UtcDateTime

MAX_DAYS = 3650


class RuntimeTokenRequest(BaseModel):
    """A token that reads the app's secrets in `scope`, and only there; it stops working `expires_in_days` from now, or at the organization's maximum, or after 90 days when neither is set; with `allowed_cidrs` it is read only from those networks."""

    scope: str = Field(min_length=1, max_length=255)
    name: str = Field(default="", max_length=255)
    expires_in_days: int | None = Field(default=None, ge=1, le=MAX_DAYS)
    allowed_cidrs: list[str] = Field(default_factory=list, max_length=50)


class RuntimeTokenView(BaseModel):
    id: str
    name: str
    scope: str
    prefix: str
    created_by: str | None
    created_at: UtcDateTime
    last_used_at: UtcDateTime | None
    last_address: str | None
    expires_at: UtcDateTime | None
    allowed_cidrs: list[str]
    revoked_at: UtcDateTime | None


class RuntimeTokenIssued(RuntimeTokenView):
    """`token` appears here and nowhere else: the platform keeps only its digest."""

    token: str


class RuntimeTokens(BaseModel):
    items: list[RuntimeTokenView]


class RuntimeSecret(BaseModel):
    name: str
    version: int
    value: str


class RuntimeSecrets(BaseModel):
    """Every secret applied to the token's scope, with its value."""

    app_id: str
    scope: str
    items: list[RuntimeSecret]


class SecretPolicyRequest(BaseModel):
    """`runtime_token_max_days` caps every runtime token issued from now on; null lifts the cap."""

    runtime_token_max_days: int | None = Field(default=None, ge=1, le=MAX_DAYS)


class SecretPolicyView(BaseModel):
    runtime_token_max_days: int | None
    updated_by: str | None
    updated_at: UtcDateTime | None
