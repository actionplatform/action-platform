"""An organization leaves the platform: its projects and apps first (repositories on the host when asked), then everything the organization owned, then the row — by an owner who typed its slug."""

from __future__ import annotations

from app.core.auth.crypto import Sealer
from app.core.db import DbSession
from app.core.db.models import Organization
from app.core.errors import Forbidden, Invalid
from app.modules.governance import FreezesService
from app.repositories.organization.removal import OrganizationRows
from app.repositories.workspace.registry import Registry
from app.schemas.refs import OrganizationRef
from app.services.projects import ProjectService
from app.services.projects.apps import AppService
from app.services.projects.organization_import.directory import ImportDirectory
from app.services.templates import TemplateRepos


class OrganizationRemoval:
    def __init__(
        self, db: DbSession, sealer: Sealer | None, registry: Registry
    ) -> None:
        self.db = db
        self.sealer = sealer
        self.registry = registry
        self.directory = ImportDirectory(db, sealer)

    def check(
        self, organization: OrganizationRef, user_id: str, confirm: str | None
    ) -> None:
        if self.directory.role_in(user_id, organization.id) != "owner":
            raise Forbidden("only an owner can delete the organization")

        if (confirm or "").strip() != organization.slug:
            raise Invalid(
                f"type the organization's slug ({organization.slug}) to confirm"
            )

    def delete(
        self,
        organization: OrganizationRef,
        user_id: str,
        confirm: str | None,
        repositories: bool,
    ) -> dict:
        self.check(organization, user_id, confirm)
        removed: list[str] = []
        deleted: list[str] = []
        projects = ProjectService(self.directory, AppService(self.registry))

        for project in self.directory.projects_of(organization.id):
            registry_ids, repos = projects.delete(organization, project, repositories)
            removed.extend(registry_ids)
            deleted.extend(repos)

        FreezesService(self.db).forget(organization.id)
        OrganizationRows(self.db).forget(organization.id)
        row = self.db.get(Organization, organization.id)

        if row is not None:
            self.db.delete(row)

        self.db.flush()
        TemplateRepos.forget(organization.id)

        return {
            "organization": organization.slug,
            "removed": removed,
            "repositories": deleted,
        }
