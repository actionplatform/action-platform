"""Background jobs and their logs."""

from __future__ import annotations

from typing import Any

from pydantic import Field

from action_platform.remote.schemas.base import Open


class JobQueued(Open):
    """A job on the worker. A deploy that waits for an approval names its request in `approval`, and `message` says so."""

    job: str
    poll: str
    status: str | None = None
    approval: str | None = None
    message: str | None = None


class Job(Open):
    id: str
    kind: str
    status: str
    attempts: int = 0
    app_id: str | None = None
    stage: str | None = None
    version: str | None = None
    error: str | None = None
    result: Any = None
    created_at: str | None = None
    updated_at: str | None = None
    finished_at: str | None = None


class LogLine(Open):
    seq: int
    line: str
    at: str | None = None


class JobLogs(Open):
    lines: list[LogLine] = Field(default_factory=list)
    next: int
    status: str
    finished: bool
