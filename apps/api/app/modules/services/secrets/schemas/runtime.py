"""Runtime tokens of an app and what the runtime endpoint answers. The token is shown once, when issued; a value is answered only by the runtime read."""

from pydantic import BaseModel, Field

from app.schemas.common import UtcDateTime


class RuntimeTokenRequest(BaseModel):
    """A token that reads the app's secrets in `scope`, and only there."""

    scope: str = Field(min_length=1, max_length=255)
    name: str = Field(default="", max_length=255)


class RuntimeTokenView(BaseModel):
    id: str
    name: str
    scope: str
    prefix: str
    created_by: str | None
    created_at: UtcDateTime
    last_used_at: UtcDateTime | None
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
