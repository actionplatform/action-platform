"""The hub catalog: create items, find them, read one with its versions and download a version's content."""

from __future__ import annotations

from dataclasses import dataclass

from app.core.db import DbSession
from app.core.errors import Conflict, NotFound
from app.modules.hub.models import HubItem, HubVersion, Kind, Visibility
from app.modules.hub.repositories import (
    BlobStore,
    DatabaseBlobStore,
    ItemStore,
    Owner,
    VersionStore,
)
from app.modules.hub.schemas import ItemRequest, loads


@dataclass(frozen=True)
class Search:
    kind: Kind | None = None
    scope: Visibility | None = None
    text: str | None = None
    target: str | None = None


class HubCatalog:
    def __init__(self, db: DbSession, blobs: BlobStore | None = None) -> None:
        self.db = db
        self.blobs = blobs or DatabaseBlobStore(db)
        self.items = ItemStore(db)
        self.versions = VersionStore(db, self.blobs)

    def create(
        self, organization_id: str, body: ItemRequest, user_id: str | None
    ) -> HubItem:
        owner = Owner(organization_id, body.project_id, body.app_id)

        if self.items.by_slug(owner, body.kind, body.slug) is not None:
            raise Conflict(f"a {body.kind.value} named {body.slug} already exists here")

        return self.items.create(
            owner,
            body.kind,
            body.slug,
            body.name,
            user_id,
            body.description,
            list(body.tags),
        )

    def search(
        self, organization_id: str, search: Search
    ) -> list[tuple[HubItem, HubVersion | None]]:
        """The organization's items matching `search`, each with its newest version not yanked; a `target` keeps only items whose newest version declares it."""
        rows = self.items.find(
            organization_id, search.kind, search.scope, text=search.text
        )
        latest = self.versions.latest_of([row.id for row in rows])
        found = [(row, latest.get(row.id)) for row in rows]

        if search.target is None:
            return found

        return [
            (row, version)
            for row, version in found
            if version is not None and search.target in loads(version.targets, [])
        ]

    def item(self, organization_id: str, item_id: str) -> HubItem:
        row = self.items.get(organization_id, item_id)

        if row is None or row.archived_at is not None:
            raise NotFound("hub item not found")

        return row

    def history(self, item: HubItem) -> list[HubVersion]:
        return self.versions.find(item.id)

    def version(self, item: HubItem, version: str) -> HubVersion:
        row = self.versions.get(item.id, version)

        if row is None:
            raise NotFound(f"version {version} not found")

        return row

    def content(self, row: HubVersion) -> bytes:
        content = self.versions.content(row)

        if content is None:
            raise NotFound("the version's content is missing")

        return content
