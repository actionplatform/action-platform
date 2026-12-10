"""The hub: items, their versions, what publishing answers and what an install plans."""

from __future__ import annotations

from typing import Any

from action_platform.remote.schemas.base import Open, UtcDateTime


class HubVersion(Open):
    id: str
    version: str
    changelog: str = ""
    targets: list[str] = []
    manifest: dict[str, Any] = {}
    sha256: str
    size: int
    quality_score: int | None = None
    quality_report: dict[str, Any] = {}
    created_at: UtcDateTime
    yanked_at: UtcDateTime | None = None


class HubItem(Open):
    id: str
    kind: str
    scope: str
    slug: str
    name: str
    description: str = ""
    tags: list[str] = []
    project_id: str | None = None
    app_id: str | None = None
    latest: str | None = None
    quality_score: int | None = None
    targets: list[str] = []


class HubItems(Open):
    items: list[HubItem]


class HubItemDetail(HubItem):
    versions: list[HubVersion] = []


class HubPublished(Open):
    version: HubVersion
    report: dict[str, Any] = {}


class HubInstallPlan(Open):
    item_id: str
    slug: str
    kind: str
    version: str
    sha256: str
    size: int
    target: str
    files: list[str] = []
    dry_run: bool
    install_id: str | None = None


class HubDownload(Open):
    content: bytes
    sha256: str
