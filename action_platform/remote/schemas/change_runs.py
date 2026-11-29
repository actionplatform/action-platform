"""Change runs: an app's pending changes on their way to the repository, and how a run stands."""

from __future__ import annotations

from typing import Any

from action_platform.remote.schemas.base import Open, UtcDateTime


class ChangeRun(Open):
    id: str
    mode: str
    status: str
    reason: str | None = None
    title: str
    overlay: str | None = None
    files: list[str] = []
    base: str = ""
    branch: str = ""
    head_sha: str = ""
    merge_sha: str = ""
    issue: dict[str, Any] | None = None
    pull_request: dict[str, Any] | None = None
    release: bool = False
    scope: str | None = None
    release_tag: str | None = None
    release_job: str | None = None
    deploy_job: str | None = None
    mergeable: bool = False
    events: list[dict[str, Any]] = []
    created_at: UtcDateTime
    finished_at: UtcDateTime | None = None
