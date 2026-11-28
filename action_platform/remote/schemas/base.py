"""Shared pieces of the answer models: UTC timestamps, open models, plain acknowledgements."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


def _utc(value: datetime) -> datetime:
    """Naive timestamps from older servers are UTC."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


UtcDateTime = Annotated[datetime, AfterValidator(_utc)]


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
