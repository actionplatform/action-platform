"""AI: the organization's settings (the key write-only) and the AI tasks an app runs: start one, read its job and its proposal."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import UtcDateTime


class AiProviderInfo(BaseModel):
    name: str
    models: list[str]
    default_model: str


class AiUsageInfo(BaseModel):
    month: str
    input_tokens: int = 0
    output_tokens: int = 0
    calls: int = 0
    total: int = 0


class AiSandbox(BaseModel):
    status: Literal["ready", "unavailable"]
    reason: str = ""
    isolation: str = ""
    network: str = ""


AiMode = Literal["ci", "sandbox"]


class AiSettingsView(BaseModel):
    enabled: bool
    available: bool
    provider: str
    model: str
    mode: AiMode = "ci"
    effective_model: str
    has_key: bool
    key_hint: str | None = None
    monthly_token_limit: int
    usage: AiUsageInfo
    providers: list[AiProviderInfo]
    updated_by: str | None = None
    updated_at: UtcDateTime | None = None
    sandbox: AiSandbox | None = None


class AiSettingsUpdate(BaseModel):
    enabled: bool
    provider: str = "xai"
    model: str = Field(default="", max_length=100)
    mode: AiMode | None = None
    monthly_token_limit: int = Field(default=0, ge=0)
    api_key: str | None = Field(default=None, max_length=500)


class AiTaskRequest(BaseModel):
    params: dict[str, Any] = {}


class AiTaskStarted(BaseModel):
    job_id: str
    task: str


class AiDropped(BaseModel):
    field: str
    reason: str


class AiTaskUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0


class AiTaskOutcome(BaseModel):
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


class AiTaskJob(BaseModel):
    job_id: str
    task: str
    status: str
    error: str | None = None
    result: AiTaskOutcome | None = None
