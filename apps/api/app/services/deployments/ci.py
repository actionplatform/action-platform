"""The CI server an app is connected to, as a runner with its own credentials — what a deploy starts a dispatched target of a CI server with, through the runner its plugin registers."""

from __future__ import annotations

from action_platform.abc.ci_runner import CIRunner
from action_platform.providers.ci import build_ci_runner
from app.core.auth.crypto import Sealer
from app.core.db import DbSession
from app.core.db.models import App
from app.repositories.projects import ProjectsRepository
from app.services.integrations.hosts.directory import IntegrationsDirectory


class AppCiRunners:
    def __init__(self, db: DbSession, sealer: Sealer | None) -> None:
        self.db = db
        self.directory = IntegrationsDirectory(db, sealer)
        self.projects = ProjectsRepository(db)

    def of(self, app: App | None) -> list[CIRunner]:
        if app is None or not app.ci_host_id:
            return []

        project = self.projects.project_of(app)

        if project is None:
            return []

        creds = self.directory.ci_credentials_for(
            project.organization_id, app.ci_host_id
        )

        if creds is None:
            return []

        return [
            build_ci_runner(
                creds.kind,
                base_url=creds.base_url,
                token=creds.token,
                username=creds.username,
            )
        ]

    def of_registry(self, registry_id: str) -> list[CIRunner]:
        return self.of(self.projects.app_of_registry(registry_id))
