"""The plain options of an organization's plugins, such as the user a Dokploy host pulls a private image with. A secret option has no tool: its value never enters the conversation."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import DESTRUCTIVE, tool
from action_platform.mcp.tools.remote.common import OrgId
from action_platform.mcp.tools.remote.connections import PluginSlug
from action_platform.remote.client import Remote


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, operation("options", "update", "plugins"), annotations=DESTRUCTIVE)
    def plugins_options_update(
        plugin: PluginSlug,
        options: Annotated[
            dict[str, str],
            Field(
                min_length=1,
                description="Option key to plain value, such as {'registry_username': 'ci-bot'}; keys not named keep what they hold",
            ),
        ],
        organization: OrgId = None,
    ) -> schemas.PluginOptions:
        """Set plain options of a plugin of the organization, as Configure on its Connect card does (needs connect.manage); it checks the connection again. A secret option, such as registry_password or an API key, is refused with where the user enters it: never pass or ask for a secret value. The answer holds the plain values and the names of the secrets kept, never a secret. Ask the user first."""
        return remote.update_plugin_options(plugin, options, organization)
