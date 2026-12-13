"""Entry point: preview or run an import into one platform organization."""

import logging
from typing import Any

from app.core.shared.credentials import Credentials
from app.repositories.base import DirectoryError
from app.repositories.workspace.registry import Registry
from app.services.projects.organization_import import client
from app.services.projects.organization_import.context import ImportContext
from app.services.projects.organization_import.directory import ImportDirectory
from app.services.projects.organization_import.people import (
    PeopleImporter,
    RoleMapping,
)
from app.services.projects.organization_import.preview import ImportPreview
from app.services.projects.organization_import.projects import ProjectImporter
from app.services.projects.organization_import.repositories import (
    RepositoryImporter,
)
from app.services.projects.organization_import.teams import TeamImporter

log = logging.getLogger(__name__)


class OrganizationImport:
    def __init__(
        self,
        writes: ImportDirectory,
        organization_id: str,
        registry: Registry,
        invites: Any = None,
    ) -> None:
        self.ctx = ImportContext(writes, registry, organization_id, invites=invites)

    @property
    def added(self) -> list[tuple[str, str]]:
        """`(app_id, registry_id)` of every app the import created and left active."""
        return self.ctx.added

    def preview(self, creds: Credentials, login: str) -> dict[str, Any]:
        return ImportPreview(self.ctx, client.directory_for(creds)).run(login)

    def run(
        self,
        creds: Credentials,
        host_id: str,
        inviter_id: str,
        login: str,
        repositories: list[str],
        teams: list[str],
        people: list[str],
        role: str,
        project_id: str | None = None,
        projects: dict[int | str, str | None] | None = None,
        roles: dict[str, str] | None = None,
        people_roles: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        mapping = RoleMapping(role, roles or {}, people_roles or {})
        into = self._project(project_id)
        host = client.directory_for(creds)
        targets = ProjectImporter(self.ctx, host).run(login, projects or {})
        by_repo = RepositoryImporter(self.ctx, host).run(
            creds,
            host_id,
            login,
            {r.lower() for r in repositories} | set(targets),
            into,
            targets,
        )
        try:
            found = PeopleImporter(self.ctx, host).run(
                inviter_id, login, {p.lower() for p in people}, mapping, bool(teams)
            )
            TeamImporter(self.ctx, host).run(
                inviter_id, login, {t.lower() for t in teams}, by_repo, found
            )
        except Exception:
            self._invited_before_failing(inviter_id, login)
            raise

        self._invited(inviter_id, login)
        self._own(by_repo.values())

        return self.ctx.summary.as_dict()

    def _invited(self, inviter_id: str, login: str) -> None:
        """One `invitation.created` per invitation the import issued and kept, with the teams it holds by then."""
        for id in self.ctx.invited:
            found = self.ctx.writes.invitation(id)

            if found is not None:
                self.ctx.writes.invited(found[0], inviter_id, imported_from=login)

    def _invited_before_failing(self, inviter_id: str, login: str) -> None:
        """Drop what the failing step left since its last checkpoint, then record the invitations that were kept; never raises, so the step's own error reaches the worker."""
        try:
            self.ctx.db.rollback()
            self._invited(inviter_id, login)
            self.ctx.checkpoint()
        except Exception:
            self.ctx.db.rollback()
            log.warning("recording the import's invitations", exc_info=True)

    def _own(self, projects) -> None:
        """Every imported project no team took goes to General, where the imported people are."""
        teamless = [p for p in projects if p.team_id is None]

        if not teamless:
            return

        general = self.ctx.writes.general_team(self.ctx.organization_id)

        for project in teamless:
            self.ctx.writes.assign_project_team(
                self.ctx.organization_id, project.id, general.id
            )

    def _project(self, project_id: str | None):
        if not project_id:
            return None

        project = self.ctx.writes.project(self.ctx.organization_id, project_id)

        if project is None:
            raise DirectoryError("project not found")

        return project
