"""A live token for a code host: the stored one, refreshed through the provider when it is about to expire, and the host an app reaches its repository through."""

from __future__ import annotations

from datetime import datetime

from action_platform.core.exception import ProviderError
from app.core.auth.crypto import Sealer
from app.core.db import DbSession
from app.core.db.models import App, SourceHost
from app.core.shared.clock import now
from app.core.shared.credentials import Credentials, CredentialsError
from app.repositories.base import REFRESH_MARGIN
from app.repositories.integrations import HostsReads, OAuthAppsReads
from app.repositories.projects import ProjectsRepository
from app.services.integrations.hosts.installation_token import as_github_app
from app.services.integrations.hosts.registry import HostProviders, host_providers


class FreshCredentials(HostsReads, OAuthAppsReads):
    def __init__(
        self,
        db: DbSession,
        sealer: Sealer | None = None,
        providers: HostProviders | None = None,
    ) -> None:
        super().__init__(db, sealer)
        self.providers = providers or host_providers()

    def credentials_for(
        self, organization_id: str, host_id: str | None
    ) -> Credentials | None:
        sealer = self.sealer

        if not host_id or sealer is None:
            return None

        host = self.host(organization_id, host_id)

        if host is None:
            return None

        if self._host_refresh_due(host):
            host = self.locked_host(host.id)

            if refresh := self._host_refresh_due(host):
                self._refresh_host(host, sealer, refresh)

        return super().credentials_for(organization_id, host_id)

    def for_app(self, organization_id: str, app: App) -> Credentials | None:
        """The live token of the host the app reaches its repository through."""
        return self.credentials_for(
            organization_id, self.app_host_id(organization_id, app)
        )

    def writer_for_app(self, organization_id: str, app: App) -> Credentials | None:
        """`for_app` for writing branches, tags and merges: on github.com the organization's GitHub App installed on the repository stands in for the connection's token."""
        return as_github_app(
            self,
            organization_id,
            self.for_app(organization_id, app),
            self.registry_url(app.registry_id),
        )

    def app_host_id(self, organization_id: str, app: App) -> str | None:
        """The app's host while it is connected, else the connected host its repository's url belongs to."""
        if app.source_host_id and self.host(organization_id, app.source_host_id):
            return app.source_host_id

        return self.host_id_for_registry(organization_id, app.registry_id)

    def relink_app_host(self, organization_id: str, app: App) -> str | None:
        """Store the host `app_host_id` resolves on the app, so a reconnected host is the app's host again."""
        host_id = self.app_host_id(organization_id, app)

        if host_id is not None and host_id != app.source_host_id:
            ProjectsRepository(self.db).set_app_host(app, host_id)

        return host_id

    @staticmethod
    def _host_refresh_due(host: SourceHost) -> str | None:
        """The sealed refresh token when the host's OAuth token is about to expire."""
        if (
            host.auth_kind == "oauth"
            and host.expires_at
            and host.expires_at - now() < REFRESH_MARGIN
        ):
            return host.refresh_token_encrypted or None

        return None

    def _refresh_host(self, host: SourceHost, sealer: Sealer, refresh: str) -> None:
        token, refreshed, expires_at = self._refresh(
            host.organization_id, host.kind, sealer.open(refresh)
        )
        host.token_encrypted = sealer.seal(token)

        if refreshed:
            host.refresh_token_encrypted = sealer.seal(refreshed)

        host.expires_at = expires_at
        self.db.flush()

    def _refresh(
        self, organization_id: str, kind: str, refresh_token: str
    ) -> tuple[str, str | None, datetime | None]:
        app = self.oauth_app(organization_id, kind)

        if app is None:
            raise CredentialsError(
                f"the {kind} token expired and no OAuth app is configured on the API to refresh it"
            )

        try:
            return self.providers.get(kind).refresh(app, refresh_token)
        except ProviderError as e:
            raise CredentialsError(str(e)) from e
