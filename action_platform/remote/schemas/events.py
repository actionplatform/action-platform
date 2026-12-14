"""The organization's events, as the event stream sends them."""

from __future__ import annotations

from action_platform.remote.schemas.base import Open, UtcDateTime


class PlatformEvent(Open):
    """`kind` is `session.created`, `session.updated`, `session.closed`, or `pull_request`, `ci_run`, `deployment` or `approval` with `.created` or `.updated`; `id` resumes the stream."""

    id: int
    kind: str
    organization_id: str
    project_id: str | None = None
    app_id: str | None = None
    subject_id: str
    status: str | None = None
    title: str | None = None
    created_at: UtcDateTime


class PlatformEvents(Open):
    """The events read in one bounded poll; `last_id` is the `after` of the next one."""

    items: list[PlatformEvent]
    last_id: int | None = None
