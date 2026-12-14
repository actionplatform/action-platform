"""The organization's events: a bounded read of the event stream, since a tool cannot hold it open."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import READ_ONLY, tool
from action_platform.mcp.tools.remote.common import OrgId
from action_platform.remote.client import Remote


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, operation("events", "poll"), annotations=READ_ONLY)
    def events_poll(
        after: Annotated[
            int | None,
            Field(
                description="The `last_id` of the previous poll; omitted, only events from now on"
            ),
        ] = None,
        wait: Annotated[
            float,
            Field(
                description="Seconds to wait for new events, at most 10; 0 reads what is stored and answers at once"
            ),
        ] = 0.0,
        kind: Annotated[
            str | None,
            Field(
                description="`session` (default) for agent sessions, `pull_request`, `ci_run`, `deployment`, `approval`, one exact kind such as `session.closed`, or empty for every kind"
            ),
        ] = "session",
        organization: OrgId = None,
    ) -> schemas.PlatformEvents:
        """The recent events of the organization on what the token reaches, oldest first: agent sessions created, updated and closed, and pull request, CI run, deployment and approval changes. Pass the answer's `last_id` as `after` on the next call to read only what is new."""
        return remote.poll_events(after, wait, kind or None, organization)
