"""The source-host credentials a clone of an app's repository runs with when no request handed them."""

from __future__ import annotations

from sqlalchemy import select

from app.core.auth.crypto import Sealer
from app.core.db.database import Database
from app.core.db.models import App, Organization, Project
from app.schemas.common import SourceCredentials
from app.services.access.directory import AccessDirectory
from app.services.access.enrich import credentials_for


class EntryCredentials:
    def __init__(self, database: Database, sealer: Sealer | None) -> None:
        self.database = database
        self.sealer = sealer

    def __call__(self, registry_id: str) -> SourceCredentials | None:
        if self.sealer is None:
            return None

        with self.database.session() as db:
            rows = db.execute(
                select(App, Organization)
                .join(Project, Project.id == App.project_id)
                .join(Organization, Organization.id == Project.organization_id)
                .where(App.registry_id == registry_id)
            ).all()
            directory = AccessDirectory(db, self.sealer)

            for app, organization in rows:
                found = credentials_for(directory, organization, app, {})

                if found.get("token"):
                    return SourceCredentials(**found)

        return None
