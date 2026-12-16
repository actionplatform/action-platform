"""Live: whether the account may publish Action Studio's tasks and routines, and which projects share. Publishing is the CLI's job, not an agent tool."""

from __future__ import annotations

from typing import Any

from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import READ_ONLY, tool
from action_platform.mcp.tools.remote.common import OrgId
from action_platform.remote.client import Remote


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, operation("live", "status"), annotations=READ_ONLY)
    def live_status(organization: OrgId = None) -> schemas.LiveStatus:
        """Whether the token may publish to Live (`can_publish`, which needs scope write) and the projects it reaches with `enabled`: whether each project shares its tasks and routines. Read only; Action Studio publishes through `action-platform live push`."""
        return remote.live_status(organization)
