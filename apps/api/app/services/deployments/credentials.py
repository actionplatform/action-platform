"""The app's source host token, resolved the way the worker does, for request paths that gate or read a deploy."""

from __future__ import annotations

from sqlalchemy import select

from app.core.auth.crypto import Sealer
from app.core.db.database import Database
from app.core.db.models import App, Organization, Project
from app.schemas import SourceCredentials
from app.services.integrations.hosts.directory import IntegrationsDirectory


class AppHostCredentials:
    def __init__(self, database: Database, sealer: Sealer | None) -> None:
        self.database = database
        self.sealer = sealer

    def of(
        self, organization: Organization | None, app: App | None
    ) -> SourceCredentials | None:
        if app is None or organization is None:
            return None

        with self.database.session() as db:
            directory = IntegrationsDirectory(db, self.sealer)
            creds = directory.credentials_for(
                organization.id, directory.app_host_id(organization.id, app)
            )

        return SourceCredentials(**creds.as_dict()) if creds else None

    def of_registry(self, registry_id: str) -> SourceCredentials | None:
        with self.database.session() as db:
            app = db.scalar(select(App).where(App.registry_id == registry_id))
            project = db.get(Project, app.project_id) if app is not None else None
            organization = (
                db.get(Organization, project.organization_id)
                if project is not None
                else None
            )

        return self.of(organization, app)
