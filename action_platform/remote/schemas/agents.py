"""Agent sessions: the coding agents people run on their own machines, registered on an app."""

from __future__ import annotations

from action_platform.remote.schemas.base import Open, UtcDateTime


class AgentSession(Open):
    """`status` is `running` or `waiting` while open, `done`, `cancelled` or `failed` once closed."""

    id: str
    project_id: str | None = None
    app_id: str | None = None
    actor_id: str | None = None
    actor_name: str | None = None
    provider: str
    model: str | None = None
    issue: str | None = None
    branch: str | None = None
    repository: str | None = None
    title: str
    status: str
    summary: str | None = None
    created_at: UtcDateTime
    updated_at: UtcDateTime
    closed_at: UtcDateTime | None = None
    proposal_id: str | None = None
    app_removed: bool = False


class AgentSessionEvent(Open):
    """`kind` is branch_created, commit, push, pull_request_opened, pull_request_merged, issue_created, ci_run, test_result, note, milestone, review, decision or blocker; other values read as they are."""

    id: str
    session_id: str
    actor_id: str | None = None
    kind: str
    title: str
    status: str | None = None
    detail: str | None = None
    url: str | None = None
    created_at: UtcDateTime


class AgentSessionEvents(Open):
    items: list[AgentSessionEvent]


class AgentSettings(Open):
    """`visibility` is `project` (everyone who sees the project), `maintainers` (only `project.manage`) or `owner` (the person who opened each session and the maintainers)."""

    visibility: str


class AgentSessions(Open):
    items: list[AgentSession]
    can_write: bool
