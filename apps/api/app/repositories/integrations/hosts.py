"""Code hosts connected to an organization, read: the hosts, the one for a url, the stored credentials. Refreshing an expired token is the service's job (`services.integrations.hosts.credentials`)."""

from __future__ import annotations

import secrets
from datetime import datetime

from sqlalchemy import select

from action_platform.core.security.origin import Origin
from app.core.db.models import RegistryEntry, SourceHost
from app.core.shared.clock import now
from app.core.shared.credentials import Credentials, connection_origin
from app.core.shared.ids import new_id
from app.repositories.base import (
    HOST_KINDS,
    HOST_LABELS,
    DirectoryBase,
    DirectoryError,
)


class HostsReads(DirectoryBase):
    def hosts_of(self, organization_id: str) -> list[SourceHost]:
        return list(
            self.db.scalars(
                select(SourceHost)
                .where(SourceHost.organization_id == organization_id)
                .order_by(SourceHost.created_at)
            )
        )

    def host(self, organization_id: str, host_id: str) -> SourceHost | None:
        return self.db.scalar(
            select(SourceHost).where(
                SourceHost.id == host_id, SourceHost.organization_id == organization_id
            )
        )

    def host_id_for_url(self, organization_id: str, url: str) -> str | None:
        """The first connected host whose origin is the url's; a url anywhere else gets no host, so no credentials."""
        target = Origin.parse(url)

        if target is None:
            return None

        return next(
            (
                h.id
                for h in self.hosts_of(organization_id)
                if connection_origin(h.kind, h.base_url) == target
            ),
            None,
        )

    def host_id_for_registry(
        self, organization_id: str, registry_id: str
    ) -> str | None:
        """The connected host the registry entry's repository url belongs to."""
        url = self.registry_url(registry_id)

        return self.host_id_for_url(organization_id, url) if url else None

    def registry_url(self, registry_id: str) -> str | None:
        return self.db.scalar(
            select(RegistryEntry.url).where(RegistryEntry.id == registry_id)
        )

    def locked_host(self, host_id: str) -> SourceHost:
        """The host row read again and held until the transaction ends."""
        return self.db.execute(
            select(SourceHost)
            .where(SourceHost.id == host_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalar_one()

    def credentials_for(
        self, organization_id: str, host_id: str | None
    ) -> Credentials | None:
        if not host_id or self.sealer is None:
            return None

        host = self.host(organization_id, host_id)

        if host is None:
            return None

        token = self.sealer.open(host.token_encrypted)

        return Credentials(
            host.kind, token, host.username, host.base_url, host.default_owner
        )


class HostsWrites(HostsReads):
    def add_host(
        self,
        organization_id: str,
        kind: str,
        name: str,
        token: str,
        base_url: str | None = None,
        username: str | None = None,
        default_owner: str | None = None,
    ) -> SourceHost:
        if self.sealer is None:
            raise DirectoryError("auth secret is not configured")

        if kind not in HOST_KINDS:
            raise DirectoryError("unknown host kind")

        if not token.strip():
            raise DirectoryError("token is required")

        host = SourceHost(
            id=new_id(),
            organization_id=organization_id,
            kind=kind,
            name=name.strip() or HOST_LABELS[kind],
            base_url=(base_url or "").strip() or None,
            username=(username or "").strip() or None,
            token_encrypted=self.sealer.seal(token.strip()),
            default_owner=(default_owner or "").strip() or None,
            auth_kind="token",
            created_at=now(),
        )
        self.db.add(host)
        self.db.flush()

        return host

    def connect_oauth_host(
        self,
        organization_id: str,
        provider: str,
        login: str,
        access_token: str,
        refresh_token: str | None,
        expires_at: datetime | None,
        base_url: str | None,
        owner: str | None = None,
        username: str | None = None,
    ) -> SourceHost:
        if self.sealer is None:
            raise DirectoryError("auth secret is not configured")

        host = self.db.scalar(
            select(SourceHost).where(
                SourceHost.organization_id == organization_id,
                SourceHost.kind == provider,
                SourceHost.auth_kind == "oauth",
                SourceHost.login == login,
            )
        )

        if host is None:
            host = SourceHost(
                id=new_id(),
                organization_id=organization_id,
                kind=provider,
                name=f"{HOST_LABELS[provider]} · {login}",
                username=username,
                default_owner=owner or login,
                auth_kind="oauth",
                login=login,
                token_encrypted="",
                created_at=now(),
            )
            self.db.add(host)
        elif owner:
            host.default_owner = owner

        host.token_encrypted = self.sealer.seal(access_token)
        host.refresh_token_encrypted = (
            self.sealer.seal(refresh_token) if refresh_token else None
        )
        host.expires_at = expires_at
        host.base_url = base_url
        self.db.flush()

        return host

    def remove_host(self, organization_id: str, host_id: str) -> None:
        host = self.host(organization_id, host_id)

        if host is not None:
            self.db.delete(host)
            self.db.flush()

    def remove_oauth_host(
        self, organization_id: str, provider: str, login: str
    ) -> None:
        for host in self.db.scalars(
            select(SourceHost).where(
                SourceHost.organization_id == organization_id,
                SourceHost.kind == provider,
                SourceHost.auth_kind == "oauth",
                SourceHost.login == login,
            )
        ):
            self.db.delete(host)

        self.db.flush()

    def update_host_token(self, organization_id: str, host_id: str, token: str) -> None:
        host = self.host(organization_id, host_id)

        if host is None:
            raise DirectoryError("host not found")

        if not token.strip():
            raise DirectoryError("token is required")

        if self.sealer is None:
            raise DirectoryError("auth secret is not configured")

        host.token_encrypted = self.sealer.seal(token.strip())
        self.db.flush()

    def set_host_owner(self, organization_id: str, host_id: str, owner: str) -> None:
        host = self.host(organization_id, host_id)

        if host is None:
            raise DirectoryError("host not found")

        host.default_owner = owner.strip() or None
        self.db.flush()

    def webhook_secret(self, organization_id: str, host_id: str) -> str | None:
        host = self.host(organization_id, host_id)

        if host is None or not host.webhook_secret_encrypted or self.sealer is None:
            return None

        return self.sealer.open(host.webhook_secret_encrypted)

    def rotate_webhook_secret(self, organization_id: str, host_id: str) -> str:
        if self.sealer is None:
            raise DirectoryError("auth secret is not configured")

        host = self.host(organization_id, host_id)

        if host is None:
            raise DirectoryError("host not found")

        secret = secrets.token_urlsafe(32)
        host.webhook_secret_encrypted = self.sealer.seal(secret)
        self.db.flush()

        return secret

    def host_by_id(self, host_id: str) -> SourceHost | None:
        return self.db.get(SourceHost, host_id)
