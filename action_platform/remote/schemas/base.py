"""Shared pieces of the answer models: UTC timestamps, open models, plain acknowledgements."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
)


def _utc(value: datetime) -> datetime:
    """Naive timestamps from older servers are UTC."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


UtcDateTime = Annotated[datetime, AfterValidator(_utc)]

_moment: TypeAdapter[datetime] = TypeAdapter(datetime)


def _moment_or_none(value: object) -> datetime | None:
    """A value that is not a timestamp, as legacy rows may hold, reads as none."""
    if value is None or isinstance(value, datetime):
        return value

    if not isinstance(value, str) or not value:
        return None

    try:
        return _moment.validate_python(value)
    except ValidationError:
        return None


MaybeUtcDateTime = Annotated[UtcDateTime | None, BeforeValidator(_moment_or_none)]


class Open(BaseModel):
    """A row the platform shapes: the fields named here are guaranteed, the rest travel as they come."""

    model_config = ConfigDict(extra="allow")


class Named(BaseModel):
    id: str
    name: str


class Created(Open):
    id: str
    name: str
    slug: str | None = None


class Ok(Open):
    ok: bool = True


class Removed(Open):
    removed: list[str] = Field(default_factory=list)
    repositories: list[str] = Field(default_factory=list)
