"""The integrations an organization connected, on one session: code hosts and services (their tokens refreshed through the providers), CI servers, OAuth apps, template sources."""

from app.repositories.integrations import (
    CiHostsWrites,
    ConnectionsWrites,
    HostsWrites,
    OAuthAppsWrites,
    TemplateSourcesWrites,
)
from app.services.integrations.connections.credentials import FreshConnections
from app.services.integrations.hosts.credentials import FreshCredentials


class IntegrationsDirectory(
    TemplateSourcesWrites,
    FreshCredentials,
    FreshConnections,
    HostsWrites,
    ConnectionsWrites,
    CiHostsWrites,
    OAuthAppsWrites,
):
    pass


__all__ = ["IntegrationsDirectory"]
