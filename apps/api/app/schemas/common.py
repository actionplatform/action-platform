"""Shapes many routes share."""

from collections.abc import Callable
from datetime import datetime, timezone
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, PlainSerializer

from app.core.shared.credentials import Credentials


def utc(value: datetime) -> datetime:
    """A timestamp with its UTC offset; naive values are UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


UtcDateTime = Annotated[
    datetime, PlainSerializer(utc, return_type=datetime, when_used="json")
]


class Named(BaseModel):
    id: str
    name: str


class Ok(BaseModel):
    ok: bool = True


class Created(BaseModel):
    id: str
    name: str
    slug: str


class Removed(BaseModel):
    removed: list[str] = []
    repositories: list[str] = []
    job: str | None = None


class AppRef(BaseModel):
    id: str
    name: str
    registry_id: str


class SourceCredentials(BaseModel):
    """A code-host token for this request and the identity commits are made with. Either half may be absent: identity alone still names the author."""

    kind: str | None = None
    token: str | None = None
    username: str | None = None
    base_url: str | None = None
    author_name: str | None = None
    author_email: str | None = None
    owner: str | None = None

    def host(self) -> Credentials | None:
        """The code-host token alone; None without a kind or a token."""
        if not self.kind or not self.token:
            return None

        return Credentials(
            self.kind, self.token, self.username, self.base_url, self.owner
        )


class SourceSpec(BaseModel):
    name: str
    url: str
    ref: str = "main"
    credentials: SourceCredentials | None = None
    organization_id: str | None = None


class PageMeta(BaseModel):
    total: int
    page: int
    per: int

    @property
    def pages(self) -> int:
        return max(1, -(-self.total // self.per))


def page_bounds(page: int, per: int) -> tuple[int, int, int]:
    """(page, per, offset) with page ≥ 1 and 1 ≤ per ≤ 100."""
    per = max(1, min(int(per), 100))
    page = max(1, int(page))

    return page, per, (page - 1) * per


T = TypeVar("T")
U = TypeVar("U")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    per: int

    def map(self, row: Callable[[T], U]) -> "Page[U]":
        """The same page with each item turned into `row(item)`."""
        return Page[U](
            items=[row(i) for i in self.items],
            total=self.total,
            page=self.page,
            per=self.per,
        )


def answered(found: Page[T], page: int | None) -> list[T] | Page[T]:
    """What a list route answers: the page when the caller asked for one, else its rows."""
    return found if page is not None else found.items


def paged(rows: list[T], page: int | None, per: int) -> list[T] | Page[T]:
    """The rows as they are, or one `Page` of them when the caller asks for a `page`."""
    if page is None:
        return rows

    page, per, offset = page_bounds(page, per)

    return Page(items=rows[offset : offset + per], total=len(rows), page=page, per=per)
