"""The repository behind an app on its code host."""

from __future__ import annotations

from action_platform.abc.source_host import SupportsRepoDeletion
from action_platform.core.exception import ProviderError
from action_platform.providers.source import build_source_host
from app.core.db.models import App
from app.core.errors import Conflict, Upstream
from app.core.shared.urls import GitUrl
from app.schemas import SourceCredentials
from app.services.integrations.hosts import HostCredentials
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.projects.apps.base import AppsBase


class AppRemote(AppsBase):
    def repository_of(self, id: str) -> tuple[str, str] | None:
        """(kind, owner/name) of the remote this app was pushed to or added from; None when it has none. Never clones."""
        entry = self.registry.get(id)

        if not entry.url:
            return None

        host = (self.configs.get(id) or {}).get("source_host") or {}

        repo = host.get("repo") or GitUrl(entry.url).repo
        kind = host.get("kind") or GitUrl(entry.url).kind

        if not repo or not kind:
            return None

        return kind, repo

    def delete_repository(self, id: str, credentials: SourceCredentials) -> str:
        """Delete the remote repository behind the app with `credentials`; returns owner/name."""
        remote = self.repository_of(id)

        if remote is None:
            raise Conflict("this app has no remote repository")

        kind, repo = remote

        if credentials.kind and credentials.kind != kind:
            raise Conflict(
                f"the app lives on {kind}; the connected host is {credentials.kind}",
            )

        host = build_source_host(
            kind,
            repo,
            base_url=credentials.base_url,
            token=credentials.token,
            username=credentials.username,
        )

        if not isinstance(host, SupportsRepoDeletion):
            raise Conflict(f"{host.name} cannot delete repositories")

        try:
            host.delete_repository(repo)
        except ProviderError as e:
            raise Upstream(str(e)) from e

        return repo

    def deletion_credentials(
        self, writes: IntegrationsDirectory, organization_id: str, app: App
    ) -> SourceCredentials | None:
        """The credentials that delete the repository behind `app` with the host attached to it; None when the app has no remote."""
        remote = self.repository_of(app.registry_id)

        if remote is None:
            return None

        creds = HostCredentials(writes).for_app(organization_id, app)

        if creds is None:
            raise Conflict(
                f"{app.name} lives on {remote[0]} but no connected host is attached to it; "
                "attach one in the app's settings or keep the repository",
            )

        return creds
