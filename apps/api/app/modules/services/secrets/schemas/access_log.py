"""The secrets access log of an app."""

from pydantic import BaseModel

from app.schemas.common import UtcDateTime


class AccessLogView(BaseModel):
    id: str
    secret_id: str | None
    name: str
    scope: str
    action: str
    outcome: str
    version: int | None
    actor_id: str | None
    detail: str
    created_at: UtcDateTime


class AccessLog(BaseModel):
    items: list[AccessLogView]
