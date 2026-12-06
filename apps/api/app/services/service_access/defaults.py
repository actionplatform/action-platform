"""The repository settings an organization wants on every repository: kept per organization, written on a repository when its app joins the platform."""

from __future__ import annotations

import logging

from action_platform.core.service_access import AccessError
from action_platform.providers.access.github import RepoSettingsChange
from app.core.auth.crypto import Sealer
from app.core.db.database import Database
from app.core.shared.urls import GitUrl
from app.services.integrations.plugins.options import DbOptions
from app.services.organization.audit import AuditKind, AuditTrail
from app.services.service_access.hosts import checks_for

SLUG = "access"
KEY = "repo_defaults"
log = logging.getLogger("action_platform.service_access")


class RepoDefaults:
    def __init__(
        self, database: Database, sealer: Sealer | None, organization_id: str
    ) -> None:
        self.database = database
        self.sealer = sealer
        self.organization_id = organization_id

    def get(self) -> RepoSettingsChange:
        stored = self._options().get(KEY) or {}

        return RepoSettingsChange(**stored)

    def set(
        self, change: RepoSettingsChange, actor_id: str | None = None
    ) -> RepoSettingsChange:
        """Keep `change` as the default, replacing the one before; a field left out is dropped."""
        before = self.get()
        self._options().set(KEY, change.fields())

        if before != change:
            with self.database.session() as db:
                AuditTrail(db).record(
                    self.organization_id,
                    AuditKind.REPO_SETTINGS_DEFAULT_CHANGED,
                    actor_id,
                    "default repository settings",
                    before=before.fields(),
                    after=change.fields(),
                )

        return change

    def apply(self, url: str | None) -> list[str]:
        """Write the default on the repository at `url`, when it is one of the organization's on the connected host; the names of the settings it changed. Never raises: a repository the host will not change is logged and left."""
        change = self.get()
        full = GitUrl(url).repo

        if not change.fields() or not full or "/" not in full:
            return []

        owner, name = full.split("/", 1)

        try:
            checks = checks_for(self.database, self.sealer, self.organization_id)
            plan = checks.set_repo_settings_in(change, owner, name)
        except AccessError as e:
            log.info("default repository settings on %s: %s", full, e)

            return []

        if plan.errors:
            log.warning("default repository settings on %s: %s", full, plan.errors)

        return sorted(
            {k for r in plan.repos if r.repo not in plan.errors for k in r.after}
        )

    def _options(self) -> DbOptions:
        return DbOptions(self.database, SLUG, self.organization_id, self.sealer)
