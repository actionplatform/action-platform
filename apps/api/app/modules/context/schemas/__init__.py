"""The context entries over HTTP."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from app.schemas.common import UtcDateTime

MAX_TAGS = 10
MAX_BODY_CHARS = 32 * 1024


def _printable(value: str) -> str:
    if "\x00" in value:
        raise ValueError("NUL characters are not allowed")

    return value


Title = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(_printable),
]
Body = Annotated[
    str, StringConstraints(max_length=MAX_BODY_CHARS), AfterValidator(_printable)
]
Tag = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        min_length=1,
        max_length=32,
        pattern=r"^[A-Za-z0-9._-]+$",
    ),
]


class EntryRequest(BaseModel):
    """`body` is Markdown, at most 8 KB once encoded as UTF-8; `tags` are short words (letters, digits, `.`, `_`, `-`), stored in lower case."""

    title: Title
    body: Body = ""
    tags: list[Tag] = Field(default_factory=list, max_length=MAX_TAGS)


class EntryChange(BaseModel):
    """What a PATCH changes; a field left out keeps its value."""

    title: Title | None = None
    body: Body | None = None
    tags: list[Tag] | None = Field(default=None, max_length=MAX_TAGS)


class EntryView(BaseModel):
    id: str
    project_id: str | None
    app_id: str | None
    title: str
    body: str
    tags: list[str]
    state: str = "saved"
    session_id: str | None = None
    created_by: str | None
    updated_by: str | None
    created_at: UtcDateTime
    updated_at: UtcDateTime


class Proposals(BaseModel):
    """Entries agent sessions proposed for the app, newest first; none reaches the app's context until a person saves it."""

    items: list[EntryView]
    can_write: bool


class Entries(BaseModel):
    """The entries found, and what the caller may do with them."""

    items: list[EntryView]
    can_write: bool
    can_delete: bool


__all__ = [
    "MAX_TAGS",
    "Entries",
    "Proposals",
    "EntryChange",
    "EntryRequest",
    "EntryView",
]
