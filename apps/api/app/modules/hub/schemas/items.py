"""Hub items and versions as the API reads and writes them."""

from __future__ import annotations

import json
from typing import Annotated, Any

from pydantic import BaseModel, Field, StringConstraints

from app.modules.hub.models import HubItem, HubVersion, Kind, Visibility
from app.schemas.common import UtcDateTime

SLUG = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
TARGET = r"^[a-z0-9]+(?:[-_.][a-z0-9]+)*$"
SHA256 = r"^[0-9a-f]{64}$"

Slug = Annotated[str, StringConstraints(pattern=SLUG, max_length=64)]
Target = Annotated[str, StringConstraints(pattern=TARGET, max_length=64)]
Tag = Annotated[str, StringConstraints(min_length=1, max_length=40)]


def loads(text: str | None, default: Any) -> Any:
    try:
        return json.loads(text) if text else default
    except ValueError:
        return default


class ItemRequest(BaseModel):
    """No `project_id` makes it the organization's item; `project_id` one project's; `project_id` and `app_id` one app's."""

    kind: Kind
    slug: Slug
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=1024)
    tags: list[Tag] = Field(default_factory=list, max_length=20)
    project_id: str | None = None
    app_id: str | None = None


class VersionView(BaseModel):
    id: str
    version: str
    changelog: str
    targets: list[str]
    manifest: dict[str, Any]
    sha256: str
    size: int
    quality_score: int | None
    quality_report: dict[str, Any]
    ruleset_version: str | None
    created_by: str | None
    created_at: UtcDateTime
    yanked_at: UtcDateTime | None

    @classmethod
    def of(cls, row: HubVersion) -> VersionView:
        return cls(
            id=row.id,
            version=row.version,
            changelog=row.changelog,
            targets=loads(row.targets, []),
            manifest=loads(row.manifest, {}),
            sha256=row.blob_sha256,
            size=row.size,
            quality_score=row.quality_score,
            quality_report=loads(row.quality_report, {}),
            ruleset_version=row.ruleset_version,
            created_by=row.created_by,
            created_at=row.created_at,
            yanked_at=row.yanked_at,
        )


class ItemView(BaseModel):
    id: str
    kind: Kind
    scope: Visibility
    slug: str
    name: str
    description: str
    tags: list[str]
    project_id: str | None
    app_id: str | None
    created_by: str | None
    created_at: UtcDateTime | None
    latest: str | None = None
    quality_score: int | None = None
    targets: list[str] = []
    read_only: bool = False
    source: str = "hub"

    @classmethod
    def of(cls, row: HubItem, latest: HubVersion | None = None) -> ItemView:
        return cls(
            id=row.id,
            kind=Kind(row.kind),
            scope=Visibility(row.scope),
            slug=row.slug,
            name=row.name,
            description=row.description,
            tags=loads(row.tags, []),
            project_id=row.project_id,
            app_id=row.app_id,
            created_by=row.created_by,
            created_at=row.created_at,
            latest=latest.version if latest else None,
            quality_score=latest.quality_score if latest else None,
            targets=loads(latest.targets, []) if latest else [],
        )


class Items(BaseModel):
    items: list[ItemView]


class ItemDetail(ItemView):
    versions: list[VersionView] = []
    can_yank: bool = False
