"""An app's services and the kinds the platform offers."""

from pydantic import BaseModel, Field

from app.schemas.common import UtcDateTime


class ServiceKindView(BaseModel):
    kind: str
    name: str
    description: str
    providers: list[str]


class AppServiceView(BaseModel):
    kind: str
    name: str
    provider: str
    enabled_by: str | None
    created_at: UtcDateTime
    summary: dict[str, int] = Field(default_factory=dict)


class AppServices(BaseModel):
    items: list[AppServiceView]
    available: list[ServiceKindView]


class ServiceEnable(BaseModel):
    """No provider takes the kind's first."""

    provider: str | None = None
