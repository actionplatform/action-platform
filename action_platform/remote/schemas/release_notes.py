"""AI release notes of a tag: the job that wrote them and the host release body they give."""

from __future__ import annotations

from action_platform.remote.schemas.base import Open


class ReleaseNotesDropped(Open):
    field: str
    reason: str


class ReleaseNotes(Open):
    job_id: str
    tag: str
    status: str
    dry_run: bool = True
    body: str | None = None
    url: str | None = None
    provider: str | None = None
    model: str | None = None
    reused: bool = False
    dropped: list[ReleaseNotesDropped] = []
