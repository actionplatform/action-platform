"""AI settings of an organization: opt-in, provider, model, the key (write-only) and the monthly token limit."""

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


class AiSettingsView(BaseModel):
    enabled: bool
    available: bool
    provider: str
    model: str
    effective_model: str
    has_key: bool
    key_hint: str | None = None
    monthly_token_limit: int
    usage: AiUsageInfo
    providers: list[AiProviderInfo]
    updated_by: str | None = None
    updated_at: UtcDateTime | None = None


class AiSettingsUpdate(BaseModel):
    enabled: bool
    provider: str = "xai"
    model: str = Field(default="", max_length=100)
    monthly_token_limit: int = Field(default=0, ge=0)
    api_key: str | None = Field(default=None, max_length=500)
