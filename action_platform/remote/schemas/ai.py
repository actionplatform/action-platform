"""AI tasks an app runs on the hosted platform: the job that starts one and the proposal it answers with."""

from __future__ import annotations

from typing import Any

from action_platform.remote.schemas.base import Open


class AiTaskStarted(Open):
    job_id: str
    task: str


class AiDropped(Open):
    field: str
    reason: str


class AiTaskUsage(Open):
    input_tokens: int = 0
    output_tokens: int = 0


class AiTaskOutcome(Open):
    task: str
    value: dict[str, Any]
    dropped: list[AiDropped] = []
    evidence: list[str] = []
    usage: AiTaskUsage = AiTaskUsage()
    provider: str
    model: str
    prompt_version: str
    digest: str
    attempts: int = 1
    skipped: list[str] = []
    notices: list[str] = []
    reused: bool = False
    result_id: str | None = None


class AiTaskJob(Open):
    job_id: str
    task: str
    status: str
    error: str | None = None
    result: AiTaskOutcome | None = None
