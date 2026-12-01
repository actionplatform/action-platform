"""An app's source-host credentials as a clone, a commit or a host call takes them, resolved one way on every path."""

from __future__ import annotations

from app.core.auth.crypto import Sealer
from app.core.db.database import Database
from app.core.db.models import App
from app.core.shared.credentials import Credentials
from app.repositories.organization import OrganizationsReads
from app.repositories.projects import ProjectsRepository
from app.schemas.common import SourceCredentials
from app.services.integrations.hosts.credentials import FreshCredentials


class HostCredentials:
    """On one session: the app's host token, with the organization's commit identity when asked."""

    def __init__(self, hosts: FreshCredentials) -> None:
        self.hosts = hosts

    def for_app(
        self,
        organization_id: str,
        app: App,
        with_author: bool = False,
        as_app: bool = False,
    ) -> SourceCredentials | None:
        """`as_app` asks for the token that writes branches, tags and merges: the GitHub App's on github.com when it is installed there."""
        creds = (
            self.hosts.writer_for_app(organization_id, app)
            if as_app
            else self.hosts.for_app(organization_id, app)
        )

        return self._source(organization_id, creds, with_author)

    def for_url(
        self, organization_id: str, url: str | None, with_author: bool = False
    ) -> SourceCredentials | None:
        """For a repository not registered yet: the connected host its url belongs to."""
        host_id = self.hosts.host_id_for_url(organization_id, url) if url else None
        creds = self.hosts.credentials_for(organization_id, host_id)

        return self._source(organization_id, creds, with_author)

    def for_registry(self, registry_id: str) -> SourceCredentials | None:
        """The first app on the entry whose host still hands out a token, with its organization's identity."""
        for app, organization_id in ProjectsRepository(self.hosts.db).apps_of_registry(
            registry_id
        ):
            found = self.for_app(organization_id, app, with_author=True)

            if found is not None and found.token:
                return found

        return None

    def _source(
        self, organization_id: str, creds: Credentials | None, with_author: bool
    ) -> SourceCredentials | None:
        token = creds.as_dict() if creds else {}

        if not with_author:
            return SourceCredentials(**token) if token else None

        name, email = OrganizationsReads(self.hosts.db).git_author_of(organization_id)

        return SourceCredentials(**token, author_name=name, author_email=email)


class AppHostCredentials:
    """The same resolution on a session of its own, for request paths and jobs that hold none; the git_auth resolver of every process that clones."""

    def __init__(self, database: Database, sealer: Sealer | None) -> None:
        self.database = database
        self.sealer = sealer

    def of(
        self, organization_id: str | None, app: App | None
    ) -> SourceCredentials | None:
        if organization_id is None or app is None or self.sealer is None:
            return None

        with self.database.session() as db:
            found = HostCredentials(FreshCredentials(db, self.sealer)).for_app(
                organization_id, app, with_author=True
            )

        return found if found is not None and found.token else None

    def of_registry(self, registry_id: str) -> SourceCredentials | None:
        if self.sealer is None:
            return None

        with self.database.session() as db:
            return HostCredentials(FreshCredentials(db, self.sealer)).for_registry(
                registry_id
            )

    def __call__(self, registry_id: str) -> SourceCredentials | None:
        return self.of_registry(registry_id)
