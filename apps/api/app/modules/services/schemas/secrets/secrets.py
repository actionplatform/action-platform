"""The secrets catalog of an app. A value goes in, write-only; no answer ever carries one."""

from pydantic import BaseModel, Field, SecretStr

from app.schemas.common import UtcDateTime

NAME = r"^[A-Za-z_][A-Za-z0-9_.-]*$"
MAX_VALUE = 64 * 1024

Value = Field(min_length=1, max_length=MAX_VALUE)


class SecretRequest(BaseModel):
    """A new secret applied to one or several of the app's scopes; another secret of the same name may hold the other scopes."""

    name: str = Field(min_length=1, max_length=128, pattern=NAME)
    value: SecretStr = Value
    scopes: list[str] = Field(min_length=1)


class SecretWrite(BaseModel):
    """Overwrite the value everywhere the secret is applied; `scopes`, when sent, becomes its new set of scopes."""

    value: SecretStr = Value
    scopes: list[str] | None = Field(default=None, min_length=1)


class SecretRetry(BaseModel):
    """No value copies it from a scope where it was applied."""

    value: SecretStr | None = Field(default=None, min_length=1, max_length=MAX_VALUE)


class SecretScopeView(BaseModel):
    scope: str
    state: str
    version: int
    error: str
    updated_at: UtcDateTime


class SecretView(BaseModel):
    id: str
    name: str
    version: int
    scopes: list[SecretScopeView]
    created_by: str | None
    updated_by: str | None
    created_at: UtcDateTime
    updated_at: UtcDateTime


class Secrets(BaseModel):
    items: list[SecretView]
