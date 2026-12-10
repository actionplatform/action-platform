"""Finding a hub item by the id or slug a person gives, and the newest version it has."""

from __future__ import annotations

from action_platform.core.release.versioning import Version
from action_platform.remote.client import Remote
from action_platform.remote.schemas import HubItem, HubItemDetail


def find(
    remote: Remote,
    ref: str,
    kind: str | None = None,
    project: str | None = None,
    app: str | None = None,
    organization: str | None = None,
) -> HubItem | None:
    """The item `ref` names: an id, or a slug at the scope of `project` and `app`."""
    rows = remote.hub_items(kind=kind, organization=organization).items
    by_id = [row for row in rows if row.id == ref]

    if by_id:
        return by_id[0]

    same = [
        row
        for row in rows
        if row.slug == ref and row.project_id == project and row.app_id == app
    ]

    return same[0] if same else None


def newest(detail: HubItemDetail) -> str | None:
    found = [
        Version.parse(row.version)
        for row in detail.versions
        if Version.is_valid(row.version)
    ]

    return str(max(found)) if found else None
