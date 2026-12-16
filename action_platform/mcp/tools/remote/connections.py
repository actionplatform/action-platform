"""The organization's plugin connections: running their check and the brief that makes one pass it."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.mcp import schemas
from action_platform.mcp.annotations import READ_ONLY, tool
from action_platform.mcp.tools.remote.common import OrgId
from action_platform.remote.client import Remote

PluginSlug = Annotated[
    str,
    Field(
        description="the plugin's slug, as its Connect card shows it, e.g. aws-lambda or dokploy"
    ),
]


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, annotations=READ_ONLY)
    def test_connection(
        plugin: PluginSlug, organization: OrgId = None
    ) -> schemas.ConnectionResult:
        """Internal: the platform resolves connections itself; prefer the resource tools (deployments_*, pipelines_*). Run a plugin connection's check now, as Test on its Connect card does (needs connect.manage): the platform asks the plugin's service with the organization's options and identity and keeps the answer. `status` is connected, unauthorized, error or not_configured; `detail` is what the service answered and `facts` what the check reported (for AWS the role, the token subject and prefix tag; for Dokploy the URL). Secrets are never in it."""
        return remote.test_connection(plugin, organization)

    @tool(mcp, annotations=READ_ONLY)
    def connection_fix_prompt(plugin: PluginSlug, organization: OrgId = None) -> str:
        """Internal: the platform resolves connections itself; prefer the resource tools (deployments_*, pipelines_*). The Markdown brief that makes a plugin connection pass its check, from its last result: the plugin, the status, what the service answered and the facts the check reported (for AWS the role, the token subject and prefix tag, with the trust condition to add; for Dokploy the URL), the options it needs, the exact steps, then test_connection (or Test on its Connect card). Secrets are never in it. Same data as the Connect card; paste it into any agent terminal or follow it yourself."""
        return remote.connection_fix_prompt(plugin, organization)
