"""The agent sessions over HTTP."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

from app.schemas.common import UtcDateTime

MAX_SUMMARY_CHARS = 8 * 1024


def _printable(value: str) -> str:
    if "\x00" in value:
        raise ValueError("NUL characters are not allowed")

    return value


Provider = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9._-]+$",
    ),
]
Title = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(_printable),
]
Short = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=255),
    AfterValidator(_printable),
]
Summary = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=MAX_SUMMARY_CHARS),
    AfterValidator(_printable),
]
Open = Literal["running", "waiting"]
Closed = Literal["done", "cancelled", "failed"]
Visibility = Literal["project", "maintainers", "owner"]


class AgentSettings(BaseModel):
    """Who sees the project's agent sessions: `project` everyone who sees the project, `maintainers` only `project.manage`, `owner` the person who opened each session and the maintainers."""

    model_config = ConfigDict(extra="forbid")

    visibility: Visibility = "project"


class SessionRequest(BaseModel):
    """`provider` names the agent (`claude-code`, `codex`, `gemini-cli`, `copilot`); `issue`, `branch` and `repository` say what it works on; `started_at` keeps the real start of a session recorded late, never after now."""

    provider: Provider
    title: Title
    model: Short | None = None
    issue: Short | None = None
    branch: Short | None = None
    repository: Short | None = None
    started_at: UtcDateTime | None = None


class SessionChange(BaseModel):
    """What a PATCH changes on an open session; a field left out keeps its value."""

    status: Open | None = None
    title: Title | None = None
    branch: Short | None = None
    issue: Short | None = None


class SessionClose(BaseModel):
    """`summary` is Markdown: the decisions and pitfalls worth keeping, at most 8 KB; `closed_at` keeps the real end of a session closed late, between its start and now."""

    status: Closed
    summary: Summary | None = None
    closed_at: UtcDateTime | None = None


class SessionView(BaseModel):
    id: str
    project_id: str | None
    app_id: str | None
    actor_id: str | None
    actor_name: str | None
    provider: str
    model: str | None
    issue: str | None
    branch: str | None
    repository: str | None = None
    title: str
    status: str
    summary: str | None
    created_at: UtcDateTime
    updated_at: UtcDateTime
    closed_at: UtcDateTime | None
    proposal_id: str | None = None
    app_removed: bool = False


class EventRequest(BaseModel):
    """What a client records on its own: a CI run it follows, a test result, a note, a milestone, a review, a decision or a blocker; `status` such as `passed` or `failed`."""

    kind: Literal[
        "ci_run", "test_result", "note", "milestone", "review", "decision", "blocker"
    ]
    title: Title
    status: (
        Annotated[
            str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)
        ]
        | None
    ) = None
    detail: Summary | None = None
    url: Short | None = None


class EventView(BaseModel):
    id: str
    session_id: str
    actor_id: str | None
    kind: str
    title: str
    status: str | None
    detail: str | None
    url: str | None
    created_at: UtcDateTime


class Events(BaseModel):
    """A session's timeline, oldest first."""

    items: list[EventView]


class SessionPage(BaseModel):
    """One page of the organization's sessions the caller sees, newest first, and whether the caller may open one."""

    items: list[SessionView]
    total: int
    page: int
    per: int
    can_write: bool


class Sessions(BaseModel):
    """The sessions found, newest first, and whether the caller may open one."""

    items: list[SessionView]
    can_write: bool


__all__ = [
    "AgentSettings",
    "Closed",
    "EventRequest",
    "EventView",
    "Events",
    "Open",
    "SessionChange",
    "SessionClose",
    "SessionPage",
    "SessionRequest",
    "SessionView",
    "Sessions",
    "Visibility",
]
