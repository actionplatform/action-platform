"""Fix with AI: the run a start answers with, and how a run stands."""

from __future__ import annotations

from typing import Any

from action_platform.remote.schemas.base import Open, UtcDateTime


class AiFixQueued(Open):
    job_id: str
    mode: str = "sandbox"
    status: str = "queued"


class AiFixRun(Open):
    job_id: str
    app_id: str
    kind: str
    mode: str = "sandbox"
    status: str
    attempt: int = 0
    max_attempts: int = 0
    reason: str | None = None
    summary: str | None = None
    branch: str | None = None
    head_sha: str | None = None
    pull_request: dict[str, Any] | None = None
    issue: dict[str, Any] | None = None
    events: list[dict[str, Any]] = []
    usage: dict[str, int]
    created_at: UtcDateTime
    finished_at: UtcDateTime | None = None
