"""Fix with AI: what starts a run, how it stands, and its transcript."""

from typing import Any, Literal

from pydantic import BaseModel

from app.schemas.common import UtcDateTime

AiFixKind = Literal["security_fix_ai", "ci_fix_ai"]
AiFixStatus = Literal[
    "queued",
    "running",
    "waiting_ci",
    "pr_opened",
    "ready",
    "unverified",
    "no_pr",
    "failed",
    "cancelled",
]
AiFixMode = Literal["ci", "sandbox"]


class AiFixRequest(BaseModel):
    kind: AiFixKind
    run: int | None = None
    job: str = ""
    pull_request: int | None = None


class AiFixQueued(BaseModel):
    job_id: str
    mode: AiFixMode = "sandbox"
    status: AiFixStatus = "queued"


class AiFixPullRequest(BaseModel):
    number: int
    url: str


class AiFixIssue(BaseModel):
    number: int
    url: str


class AiFixEvent(BaseModel):
    at: str
    step: str
    detail: str = ""


class AiFixUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0


class AiFixRunView(BaseModel):
    job_id: str
    app_id: str
    kind: AiFixKind
    mode: AiFixMode = "sandbox"
    status: AiFixStatus
    attempt: int = 0
    max_attempts: int = 0
    cancel_requested: bool = False
    base: str | None = None
    branch: str | None = None
    isolation: str | None = None
    summary: str | None = None
    reason: str | None = None
    tests: str | None = None
    provider: str | None = None
    model: str | None = None
    steps: int = 0
    usage: AiFixUsage
    pull_request: AiFixPullRequest | None = None
    issue: AiFixIssue | None = None
    head_sha: str | None = None
    events: list[AiFixEvent] = []
    created_at: UtcDateTime
    finished_at: UtcDateTime | None = None


class AiFixTranscript(BaseModel):
    job_id: str
    entries: list[dict[str, Any]]
