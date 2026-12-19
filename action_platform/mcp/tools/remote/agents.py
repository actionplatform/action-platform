"""Agent sessions: register the agent's own run on an app so the team sees who works on what, then close it with what it learned."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import AppId, app_in_project, org_of
from action_platform.remote.client import Remote

SessionId = Annotated[str, Field(description="Session id from agent_sessions_create")]
Branch = Annotated[str | None, Field(description="The git-flow branch it works on")]
Issue = Annotated[str | None, Field(description="The issue number or key")]


def target(remote: Remote, app: str) -> tuple[str, str, str | None]:
    """(project id, app id, organization) of the app an agent names."""
    row, ref = app_in_project(remote, app)

    return row.id, ref.id, org_of(row)


def session_target(
    remote: Remote, app: str
) -> tuple[str | None, str | None, str | None]:
    """Like `target`, but (None, None, None) once the app was removed: the session is then reached through the organization."""
    try:
        return target(remote, app)
    except ActionPlatformError:
        return None, None, None


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, operation("agent_sessions", "list"), annotations=READ_ONLY)
    def agent_sessions_list(
        app: AppId,
        status: Annotated[
            str | None,
            Field(
                description="`open`, `closed` or one status: running, waiting, done, cancelled, failed"
            ),
        ] = None,
        actor: Annotated[
            str | None, Field(description="A person's id, or `me`")
        ] = None,
        limit: Annotated[int | None, Field(description="At most 100")] = None,
    ) -> schemas.AgentSessions:
        """The agent sessions on an app, newest first: who runs which agent, on which issue and branch, and how each ended. Read the open ones before starting work so two agents do not take the same issue."""
        project_id, app_id, org = target(remote, app)

        return remote.agent_sessions(project_id, app_id, status, actor, limit, org)

    @tool(mcp, operation("agent_sessions", "get"), annotations=READ_ONLY)
    def agent_sessions_get(id: SessionId, app: AppId) -> schemas.AgentSession:
        """One agent session, with its summary once closed."""
        project_id, app_id, org = session_target(remote, app)

        return remote.agent_session(project_id, app_id, id, org)

    @tool(mcp, operation("agent_sessions", "create"), annotations=REACHES_OUT)
    def agent_sessions_create(
        app: AppId,
        provider: Annotated[
            str,
            Field(
                description="The agent: claude-code, codex, gemini-cli, copilot or another short name"
            ),
        ],
        title: Annotated[str, Field(description="What the session sets out to do")],
        model: Annotated[str | None, Field(description="The model it runs")] = None,
        issue: Issue = None,
        branch: Branch = None,
    ) -> schemas.AgentSession:
        """Open a session for this agent's work on an app, as the token's person; it starts `running`. Sessions are recorded on their own by the Claude Code hooks the CLI installs: call this once at the start of work only when no hook runs (Codex, Cursor, other clients). Keep the returned id and pass it as `session_id` to the tools that change the app. Needs app.flow (developer or higher)."""
        project_id, app_id, org = target(remote, app)
        body = {
            k: v
            for k, v in (
                ("provider", provider),
                ("title", title),
                ("model", model),
                ("issue", issue),
                ("branch", branch),
            )
            if v is not None
        }

        return remote.create_agent_session(project_id, app_id, body, org)

    @tool(mcp, operation("agent_sessions", "update"), annotations=REACHES_OUT)
    def agent_sessions_update(
        id: SessionId,
        app: AppId,
        status: Annotated[
            Literal["running", "waiting"] | None,
            Field(
                description="`waiting` while it waits for the user, `running` again after"
            ),
        ] = None,
        title: Annotated[str | None, Field(description="New title")] = None,
        issue: Issue = None,
        branch: Branch = None,
    ) -> schemas.AgentSession:
        """Change an open session: its status, title, issue or branch; what is not given stays. Needs app.flow; only the person who opened it, or a maintainer, changes it."""
        body = {
            k: v
            for k, v in (
                ("status", status),
                ("title", title),
                ("issue", issue),
                ("branch", branch),
            )
            if v is not None
        }

        if not body:
            raise ActionPlatformError(
                "give status, title, issue or branch: nothing to change"
            )

        project_id, app_id, org = target(remote, app)

        return remote.update_agent_session(project_id, app_id, id, body, org)

    @tool(mcp, operation("agent_sessions", "close"), annotations=REACHES_OUT)
    def agent_sessions_close(
        id: SessionId,
        app: AppId,
        status: Annotated[
            Literal["done", "cancelled", "failed"],
            Field(description="How the session ended"),
        ],
        summary: Annotated[
            str | None,
            Field(
                description="Short Markdown: the decisions and pitfalls worth keeping, at most 8 KB"
            ),
        ] = None,
    ) -> schemas.AgentSession:
        """Close the session when the work ends; a hook closes the ones it opened, so call this for the sessions you opened with agent_sessions_create. Needs app.flow; only the person who opened it, or a maintainer, closes it."""
        project_id, app_id, org = session_target(remote, app)
        body = {"status": status, **({"summary": summary} if summary else {})}

        return remote.close_agent_session(project_id, app_id, id, body, org)

    @tool(mcp, operation("agent_sessions", "events"), annotations=READ_ONLY)
    def agent_sessions_events(id: SessionId, app: AppId) -> schemas.AgentSessionEvents:
        """A session's timeline, oldest first: the branches, commits, pushes, pull requests and issues made with its `session_id`, and the CI runs, test results and notes recorded on it."""
        project_id, app_id, org = session_target(remote, app)

        return remote.agent_session_events(project_id, app_id, id, org)

    @tool(mcp, operation("agent_sessions", "visibility"), annotations=READ_ONLY)
    def agent_sessions_visibility(app: AppId) -> schemas.AgentSettings:
        """Who sees the agent sessions of the app's project: `project` (everyone who sees it), `maintainers` (only project.manage) or `owner` (the person who opened each session, plus maintainers). Under `maintainers` or `owner`, the list, a session and its events leave out what the caller may not see."""
        project_id, _, org = target(remote, app)

        return remote.agent_settings(project_id, org)

    @tool(mcp, operation("agent_sessions", "limit"), annotations=REACHES_OUT)
    def agent_sessions_limit(
        app: AppId,
        visibility: Annotated[
            Literal["project", "maintainers", "owner"],
            Field(description="Who sees the project's agent sessions"),
        ],
    ) -> schemas.AgentSettings:
        """Change who sees the project's agent sessions. Needs project.manage (maintainer or higher)."""
        project_id, _, org = target(remote, app)

        return remote.set_agent_settings(project_id, {"visibility": visibility}, org)

    @tool(mcp, operation("agent_sessions", "record"), annotations=REACHES_OUT)
    def agent_sessions_record(
        id: SessionId,
        app: AppId,
        kind: Annotated[
            Literal[
                "ci_run",
                "test_result",
                "note",
                "milestone",
                "review",
                "decision",
                "blocker",
            ],
            Field(
                description="A CI run it follows, a test result, a note, a milestone, a review, a decision or a blocker"
            ),
        ],
        title: Annotated[str, Field(description="One line, at most 200 characters")],
        status: Annotated[
            str | None, Field(description="Such as passed, failed or running")
        ] = None,
        detail: Annotated[
            str | None, Field(description="Markdown, at most 8 KB")
        ] = None,
        url: Annotated[
            str | None, Field(description="A link to the run or the result")
        ] = None,
    ) -> schemas.AgentSessionEvent:
        """Record a CI run, a test result, a note, a milestone, a review, a decision or a blocker on an open session. Needs app.flow; only the person who opened it, or a maintainer, records on it."""
        project_id, app_id, org = session_target(remote, app)
        body = {
            k: v
            for k, v in (
                ("kind", kind),
                ("title", title),
                ("status", status),
                ("detail", detail),
                ("url", url),
            )
            if v is not None
        }

        return remote.record_agent_session_event(project_id, app_id, id, body, org)
