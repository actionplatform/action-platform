"""The hub's entries in the organization's audit trail."""

from __future__ import annotations

from app.core.db import DbSession
from app.modules.hub.models import HubInstall, HubItem, HubVersion
from app.services.organization import AuditKind, AuditTrail


class HubAudit:
    def __init__(self, db: DbSession) -> None:
        self.trail = AuditTrail(db)

    def published(self, item: HubItem, row: HubVersion, user_id: str | None) -> None:
        self._record(
            AuditKind.HUB_PUBLISHED,
            item,
            row,
            user_id,
            score=row.quality_score,
            sha256=row.blob_sha256,
        )

    def yanked(self, item: HubItem, row: HubVersion, user_id: str | None) -> None:
        self._record(AuditKind.HUB_YANKED, item, row, user_id)

    def installed(
        self, item: HubItem, row: HubVersion, install: HubInstall, user_id: str | None
    ) -> None:
        self._record(
            AuditKind.HUB_INSTALLED,
            item,
            row,
            user_id,
            target=install.target,
            install=install.id,
        )

    def _record(
        self,
        kind: AuditKind,
        item: HubItem,
        row: HubVersion,
        user_id: str | None,
        **payload: object,
    ) -> None:
        self.trail.record(
            item.organization_id,
            kind,
            user_id,
            f"{item.slug}@{row.version}",
            item=item.id,
            item_kind=item.kind,
            scope=item.scope,
            version=row.version,
            **payload,
        )
