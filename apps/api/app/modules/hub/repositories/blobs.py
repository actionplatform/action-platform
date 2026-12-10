from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from app.modules.hub.models import HubBlob, HubItem, HubVersion


@dataclass(frozen=True)
class Stored:
    sha256: str
    size: int


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


class BlobStore(Protocol):
    """Where version content lives, addressed by its sha256; the same content is stored once."""

    def put(self, content: bytes) -> Stored: ...

    def get(self, sha256: str) -> bytes | None: ...

    def exists(self, sha256: str) -> bool: ...

    def used(self, organization_id: str) -> int: ...


class DatabaseBlobStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def put(self, content: bytes) -> Stored:
        sha256 = digest(content)

        if not self.exists(sha256):
            self.db.add(HubBlob(sha256=sha256, size=len(content), content=content))
            self.db.flush()

        return Stored(sha256=sha256, size=len(content))

    def get(self, sha256: str) -> bytes | None:
        return self.db.scalars(
            select(HubBlob.content).where(HubBlob.sha256 == sha256)
        ).one_or_none()

    def exists(self, sha256: str) -> bool:
        return (
            self.db.scalars(
                select(HubBlob.sha256).where(HubBlob.sha256 == sha256)
            ).one_or_none()
            is not None
        )

    def used(self, organization_id: str) -> int:
        """Bytes of the distinct blobs an organization's versions point to."""
        shas = (
            select(HubVersion.blob_sha256)
            .join(HubItem, HubItem.id == HubVersion.item_id)
            .where(HubItem.organization_id == organization_id)
            .distinct()
        )

        return (
            self.db.scalar(
                select(func.coalesce(func.sum(HubBlob.size), 0)).where(
                    HubBlob.sha256.in_(shas)
                )
            )
            or 0
        )
