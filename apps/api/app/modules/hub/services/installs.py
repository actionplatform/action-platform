"""Installing a version: the plan a dry run shows, and the install it records."""

from __future__ import annotations

from app.core.db import DbSession
from app.core.errors import Invalid, NotFound
from app.modules.hub.models import HubItem, HubVersion
from app.modules.hub.repositories import InstallStore
from app.modules.hub.schemas import InstallPlan, loads
from app.modules.hub.services.audit import HubAudit
from app.modules.hub.services.catalog import HubCatalog
from app.modules.hub.services.errors import Yanked
from app.modules.hub.services.packages import paths


class HubInstalls:
    def __init__(self, db: DbSession, catalog: HubCatalog) -> None:
        self.catalog = catalog
        self.installs = InstallStore(db)
        self.audit = HubAudit(db)

    def preview(self, item: HubItem, target: str, version: str | None) -> InstallPlan:
        """What installing would do; nothing is written."""
        row = self._installable(item, version)

        return self._plan(item, row, target, dry_run=True)

    def install(
        self, item: HubItem, target: str, version: str | None, user_id: str | None
    ) -> InstallPlan:
        row = self._installable(item, version)
        plan = self._plan(item, row, target, dry_run=False)
        install = self.installs.record(row.id, target, user_id)
        self.audit.installed(item, row, install, user_id)

        return plan.model_copy(update={"install_id": install.id})

    def _installable(self, item: HubItem, version: str | None) -> HubVersion:
        if version is None:
            latest = self.catalog.versions.latest_of([item.id]).get(item.id)

            if latest is None:
                raise NotFound("the item has no version to install")

            return latest

        row = self.catalog.version(item, version)

        if row.yanked_at is not None:
            raise Yanked(f"version {version} is yanked")

        return row

    def _plan(
        self, item: HubItem, row: HubVersion, target: str, dry_run: bool
    ) -> InstallPlan:
        targets = loads(row.targets, [])

        if targets and target not in targets:
            raise Invalid(
                f"version {row.version} does not support {target} (it targets {', '.join(targets)})"
            )

        return InstallPlan(
            item_id=item.id,
            slug=item.slug,
            kind=item.kind,
            version=row.version,
            sha256=row.blob_sha256,
            size=row.size,
            target=target,
            files=paths(self.catalog.content(row)),
            dry_run=dry_run,
        )
