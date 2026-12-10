from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.modules.hub.models import HubInstall, HubVersion
from app.modules.hub.repositories.blobs import BlobStore


@dataclass(frozen=True)
class Release:
    """What a new version carries besides its content."""

    version: str
    changelog: str = ""
    targets: list[str] = field(default_factory=list)
    manifest: dict[str, Any] = field(default_factory=dict)
    quality_score: int | None = None
    quality_report: dict[str, Any] = field(default_factory=dict)
    ruleset_version: str | None = None


class VersionStore:
    def __init__(self, db: DbSession, blobs: BlobStore) -> None:
        self.db = db
        self.blobs = blobs

    def create(
        self, item_id: str, release: Release, content: bytes, user_id: str | None
    ) -> HubVersion:
        stored = self.blobs.put(content)
        row = HubVersion(
            id=new_id(),
            item_id=item_id,
            version=release.version,
            changelog=release.changelog,
            targets=json.dumps(release.targets),
            manifest=json.dumps(release.manifest),
            blob_sha256=stored.sha256,
            size=stored.size,
            quality_score=release.quality_score,
            quality_report=json.dumps(release.quality_report),
            ruleset_version=release.ruleset_version,
            created_by=user_id,
            created_at=now(),
        )
        self.db.add(row)
        self.db.flush()

        return row

    def get(self, item_id: str, version: str) -> HubVersion | None:
        return self.db.scalars(
            select(HubVersion).where(
                HubVersion.item_id == item_id, HubVersion.version == version
            )
        ).one_or_none()

    def find(self, item_id: str, yanked: bool = True) -> list[HubVersion]:
        """The item's versions, newest first; the content stays in its blob."""
        query = select(HubVersion).where(HubVersion.item_id == item_id)

        if not yanked:
            query = query.where(HubVersion.yanked_at.is_(None))

        return list(
            self.db.scalars(query.order_by(HubVersion.created_at.desc(), HubVersion.id))
        )

    def latest_of(self, item_ids: list[str]) -> dict[str, HubVersion]:
        """The newest version of each item that is not yanked."""
        if not item_ids:
            return {}

        rows = self.db.scalars(
            select(HubVersion)
            .where(HubVersion.item_id.in_(item_ids), HubVersion.yanked_at.is_(None))
            .order_by(HubVersion.created_at.desc(), HubVersion.id)
        )
        latest: dict[str, HubVersion] = {}

        for row in rows:
            latest.setdefault(row.item_id, row)

        return latest

    def content(self, row: HubVersion) -> bytes | None:
        return self.blobs.get(row.blob_sha256)

    def yank(self, row: HubVersion) -> HubVersion:
        row.yanked_at = now()
        self.db.flush()

        return row


class InstallStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def record(self, version_id: str, target: str, user_id: str | None) -> HubInstall:
        row = HubInstall(
            id=new_id(),
            item_version_id=version_id,
            target=target,
            installed_by=user_id,
            installed_at=now(),
        )
        self.db.add(row)
        self.db.flush()

        return row

    def of(self, version_id: str) -> list[HubInstall]:
        return list(
            self.db.scalars(
                select(HubInstall)
                .where(HubInstall.item_version_id == version_id)
                .order_by(HubInstall.installed_at.desc(), HubInstall.id)
            )
        )
