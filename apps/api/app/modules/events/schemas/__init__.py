"""The platform events over HTTP."""

from pydantic import BaseModel

from app.schemas.common import UtcDateTime


class EventView(BaseModel):
    """One event of the stream: `kind` is `session.created`, `session.updated`, `session.closed`, or `pull_request`, `ci_run`, `deployment` or `approval` with `.created` or `.updated`."""

    id: int
    kind: str
    organization_id: str
    project_id: str | None
    app_id: str | None
    subject_id: str
    status: str | None
    title: str | None
    created_at: UtcDateTime


__all__ = ["EventView"]
