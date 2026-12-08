"""The logs, traces and alerts of an app in one scope, read by the platform through what the app's deploy resolves; an app nothing reads answers `available: false` with the reason."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import READ_ONLY, tool
from action_platform.mcp.tools.remote.common import AppId, app_in_project, org_of
from action_platform.remote.client import Remote

TAIL_MINUTES = 15

Scope = Annotated[str, Field(description="A scope name from scopes_list: dev, prod")]
Since = Annotated[
    int,
    Field(ge=1, le=1440, description="minutes back; the platform caps it at a day"),
]
Limit = Annotated[
    int,
    Field(ge=1, le=500, description="items per target; the platform caps it at 500"),
]
Filter = Annotated[
    str | None, Field(description="only the lines or traces matching this text")
]
After = Annotated[
    int | None,
    Field(
        description="epoch milliseconds: only what is newer, the last timestamp a previous call returned"
    ),
]


def read(
    remote: Remote,
    id: str,
    signal: str,
    scope: str,
    since: int,
    limit: int,
    filter: str | None = None,
    after: int | None = None,
) -> schemas.ObserveView:
    project, app = app_in_project(remote, id)

    return remote.observe(
        project.id,
        app.id,
        signal,
        scope,
        since,
        limit,
        filter,
        after,
        org_of(project),
    )


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, operation("logs", "query"), annotations=READ_ONLY)
    def logs_query(
        id: AppId,
        scope: Scope,
        since: Since = 60,
        limit: Limit = 100,
        filter: Filter = None,
    ) -> schemas.ObserveView:
        """The app's log lines in `scope` over the last `since` minutes, per deploy target, oldest first: timestamp (epoch ms), message, stream. `available` is false, with `detail`, when nothing reads this app's logs."""
        return read(remote, id, "logs", scope, since, limit, filter)

    @tool(mcp, operation("logs", "tail"), annotations=READ_ONLY)
    def logs_tail(
        id: AppId,
        scope: Scope,
        after: After = None,
        limit: Limit = 100,
        filter: Filter = None,
    ) -> schemas.ObserveView:
        """The newest log lines of the app in `scope`: those after `after`, else the last 15 minutes. Call again with the last timestamp returned to follow the log. `available` is false, with `detail`, when nothing reads this app's logs."""
        return read(remote, id, "logs", scope, TAIL_MINUTES, limit, filter, after)

    @tool(mcp, operation("traces", "list"), annotations=READ_ONLY)
    def traces_list(
        id: AppId,
        scope: Scope,
        since: Since = 60,
        limit: Limit = 100,
        filter: Filter = None,
    ) -> schemas.ObserveView:
        """The app's request traces in `scope` over the last `since` minutes, per deploy target: id, name, started_at (epoch ms), duration_ms, status. `available` is false, with `detail`, when nothing reads this app's traces."""
        return read(remote, id, "traces", scope, since, limit, filter)

    @tool(mcp, operation("alerts", "list"), annotations=READ_ONLY)
    def alerts_list(
        id: AppId,
        scope: Scope,
        limit: Limit = 100,
    ) -> schemas.ObserveView:
        """The app's alerts in `scope`, per deploy target: name, state, reason, updated_at (epoch ms). `available` is false, with `detail`, when nothing reads this app's alerts."""
        return read(remote, id, "alerts", scope, 60, limit)
