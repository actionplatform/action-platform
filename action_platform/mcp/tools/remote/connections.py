"""The organization's plugin connections: the brief that makes one pass its check."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.mcp.annotations import READ_ONLY, tool
from action_platform.mcp.tools.remote.common import OrgId
from action_platform.remote.client import Remote


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, annotations=READ_ONLY)
    def connection_fix_prompt(
        plugin: Annotated[
            str,
            Field(
                description="the plugin's slug, as its Connect card shows it, e.g. aws-lambda or dokploy"
            ),
        ],
        organization: OrgId = None,
    ) -> str:
        """The Markdown brief that makes a plugin connection pass its check, from its last result: the plugin, the status, what the service answered and the facts the check reported (for AWS the role, the token subject and prefix tag, with the trust condition to add; for Dokploy the URL), the options it needs, the exact steps, then Test on its Connect card. Secrets are never in it. Same data as the Connect card; paste it into any agent terminal or follow it yourself."""
        return remote.connection_fix_prompt(plugin, organization)
