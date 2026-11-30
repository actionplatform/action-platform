"""Apps and projects off the platform: their repositories deleted on the host first when asked, with no session open while the host answers."""

import contextlib

from action_platform.core.exception import ActionPlatformError
from app.core.auth.crypto import Sealer
from app.core.db.database import Sessions
from app.core.db.models import App, Project
from app.schemas import SourceCredentials
from app.schemas.refs import OrganizationRef
from app.services.projects.apps import AppService
from app.services.projects.organization_import.directory import ImportDirectory

Removed = tuple[list[str], list[str]]


class ProjectRemoval:
    def __init__(
        self, sessions: Sessions, sealer: Sealer | None, apps: AppService
    ) -> None:
        self.sessions = sessions
        self.sealer = sealer
        self.apps = apps

    def app(
        self, org: OrganizationRef, project: Project, app: App, repository: bool
    ) -> Removed:
        """(registry ids removed, repositories deleted on the host)."""
        deleted = self._delete_repositories(org, [app]) if repository else []
        self._forget([app.registry_id])

        with self.sessions() as db:
            ImportDirectory(db, self.sealer).delete_app(project.id, app.id)

        return [app.registry_id], deleted

    def project(
        self, org: OrganizationRef, project: Project, repositories: bool
    ) -> Removed:
        """(registry ids removed, repositories deleted on the host)."""
        with self.sessions() as db:
            apps = ImportDirectory(db, self.sealer).apps_of(project.id)

        deleted = self._delete_repositories(org, apps) if repositories else []
        registry_ids = [a.registry_id for a in apps]
        self._forget(registry_ids)

        with self.sessions() as db:
            ImportDirectory(db, self.sealer).delete_project(org.id, project.id)

        return registry_ids, deleted

    def _delete_repositories(self, org: OrganizationRef, apps: list[App]) -> list[str]:
        with self.sessions() as db:
            writes = ImportDirectory(db, self.sealer)
            doomed: list[tuple[App, SourceCredentials]] = [
                (app, creds)
                for app in apps
                if (creds := self.apps.deletion_credentials(writes, org.id, app))
            ]

        return [self.apps.delete_repository(a.registry_id, c) for a, c in doomed]

    def _forget(self, registry_ids: list[str]) -> None:
        for registry_id in registry_ids:
            with contextlib.suppress(ActionPlatformError):
                self.apps.remove(registry_id)
