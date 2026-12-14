"""Context entries: the Markdown notes people keep on an app or a project."""

from __future__ import annotations

from action_platform.remote.schemas.base import Open, UtcDateTime


class ContextEntry(Open):
    """Exactly one of `project_id` and `app_id` is set: the entry is the project's or the app's."""

    id: str
    project_id: str | None = None
    app_id: str | None = None
    title: str
    body: str
    tags: list[str] = []
    state: str = "saved"
    session_id: str | None = None
    created_by: str | None = None
    updated_by: str | None = None
    created_at: UtcDateTime
    updated_at: UtcDateTime


class ContextProposals(Open):
    """Entries agent sessions proposed for an app; none is in its context until a person saves it."""

    items: list[ContextEntry]
    can_write: bool


class ContextEntries(Open):
    items: list[ContextEntry]
    can_write: bool
    can_delete: bool
