"""The official plugins from plugins-index, listed in the hub as read-only items: imported from its `index.json`, revalidated with its ETag, never stored."""

from __future__ import annotations

from typing import Any

from app.modules.hub.models import Kind, Visibility
from app.modules.hub.schemas import ItemView
from app.modules.hub.services.catalog import Search
from app.services.templates import plugins_index

PREFIX = "plugins-index:"
SOURCE = "plugins-index"


def view(row: dict[str, Any]) -> ItemView | None:
    slug = row.get("name")

    if not isinstance(slug, str) or not slug:
        return None

    tags = [tag for tag in row.get("tags") or [] if isinstance(tag, str)]

    return ItemView(
        id=f"{PREFIX}{slug}",
        kind=Kind.PLUGIN,
        scope=Visibility.ORGANIZATION,
        slug=slug,
        name=slug,
        description=str(row.get("description") or ""),
        tags=tags,
        project_id=None,
        app_id=None,
        created_by=None,
        created_at=None,
        latest=str(row.get("latest") or "") or None,
        read_only=True,
        source=SOURCE,
    )


def matches(item: ItemView, text: str) -> bool:
    needle = text.casefold()
    fields = [item.slug, item.name, item.description, *item.tags]

    return any(needle in field.casefold() for field in fields)


class OfficialPlugins:
    def items(self) -> list[ItemView]:
        published = plugins_index.get() or {}
        rows = published.get("plugins") or []
        views = [view(row) for row in rows if isinstance(row, dict)]

        return [item for item in views if item is not None]

    def search(self, search: Search) -> list[ItemView]:
        """The official plugins matching `search`; they declare no target, so a `target` finds none."""
        wanted = search.kind in (None, Kind.PLUGIN) and search.scope in (
            None,
            Visibility.ORGANIZATION,
        )

        if not wanted or search.target is not None:
            return []

        found = self.items()

        if search.text:
            found = [item for item in found if matches(item, search.text)]

        return found

    def item(self, item_id: str) -> ItemView | None:
        if not item_id.startswith(PREFIX):
            return None

        return next((item for item in self.items() if item.id == item_id), None)
