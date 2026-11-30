"""The freeze windows an organization or a project keeps, read in the organization's time zone."""

from __future__ import annotations

from datetime import datetime

from action_platform.remote.schemas.base import Open, UtcDateTime


class FreezeRow(Open):
    """`starts_at` and `ends_at` are wall-clock times in the organization's time zone; no `project_id` is organization-wide, no `app_ids` holds every app."""

    id: str
    name: str
    starts_at: datetime
    ends_at: datetime
    repeat: str
    criticalities: list[str]
    app_ids: list[str]
    project_id: str | None
    enabled: bool
    can_edit: bool
    created_at: UtcDateTime
    updated_at: UtcDateTime


class Freezes(Open):
    timezone: str
    items: list[FreezeRow]
    can_create_organization: bool
    manageable_projects: list[str]
