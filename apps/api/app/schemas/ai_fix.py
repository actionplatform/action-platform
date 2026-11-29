"""Fix with AI: what starts a run, how it stands, and its transcript."""

from typing import Any, Literal

from pydantic import BaseModel

from app.schemas.common import UtcDateTime

AiFixKind = Literal["security_fix_ai", "ci_fix_ai"]
AiFixStatus = Literal["queued", "running", "pr_opened", "no_pr", "failed", "cancelled"]


class AiFixRequest(BaseModel):
    kind: AiFixKind
    run: int | None = None
    job: str = ""


class AiFixQueued(BaseModel):
    job_id: str


class AiFixPullRequest(BaseModel):
    number: int
    url: str


class AiFixUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0


class AiFixRunView(BaseModel):
    job_id: str
    app_id: str
    kind: AiFixKind
    status: AiFixStatus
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
    created_at: UtcDateTime
    finished_at: UtcDateTime | None = None


class AiFixTranscript(BaseModel):
    job_id: str
    entries: list[dict[str, Any]]
