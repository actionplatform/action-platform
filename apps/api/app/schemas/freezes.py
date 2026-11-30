"""Freezes, the calendar and the organization's time zone."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import UtcDateTime

Repeat = Literal["none", "weekly"]
Criticality = Literal["test", "low", "medium", "high", "critical"]
PRODUCTION: list[Criticality] = ["high", "critical"]


class TimezoneSetting(BaseModel):
    timezone: str = Field(min_length=1, max_length=64)


class FreezeRequest(BaseModel):
    """`starts_at` and `ends_at` are wall-clock times in the organization's time zone (an offset, when sent, is read into it); `project_id` makes it the freeze of one project; no `app_ids` holds every app."""

    name: str = Field(min_length=1, max_length=120)
    starts_at: datetime
    ends_at: datetime
    repeat: Repeat = "none"
    criticalities: list[Criticality] = Field(
        default_factory=lambda: list(PRODUCTION), min_length=1
    )
    app_ids: list[str] = []
    project_id: str | None = None
    enabled: bool = True


class FreezeChange(BaseModel):
    """What a PATCH changes; the project a freeze belongs to does not change."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    repeat: Repeat | None = None
    criticalities: list[Criticality] | None = Field(default=None, min_length=1)
    app_ids: list[str] | None = None
    enabled: bool | None = None


class FreezeView(BaseModel):
    id: str
    name: str
    starts_at: datetime
    ends_at: datetime
    repeat: Repeat
    criticalities: list[str]
    app_ids: list[str]
    project_id: str | None
    enabled: bool
    can_edit: bool
    created_at: UtcDateTime
    updated_at: UtcDateTime


class Freezes(BaseModel):
    """The freezes the caller sees, the zone they are read in, and where the caller may add one: organization-wide, and the projects listed."""

    timezone: str
    items: list[FreezeView]
    can_create_organization: bool
    manageable_projects: list[str]


class CalendarApp(BaseModel):
    id: str
    name: str
    project_id: str


class CalendarDeploys(BaseModel):
    app_id: str
    app: str
    project_id: str
    count: int
    last_version: str
    last_at: UtcDateTime


class CalendarBand(BaseModel):
    """How a freeze falls on a day: `starts` when it begins that day, `ends` when it lifts that day (HH:MM), neither for all day."""

    freeze_id: str
    name: str
    starts: str | None
    ends: str | None


class CalendarDay(BaseModel):
    date: date
    in_month: bool
    deploys: list[CalendarDeploys]
    freezes: list[CalendarBand]
    held: int


class Calendar(BaseModel):
    """A month, Monday first, in the organization's time zone: production deploys per day and app from the deployment records, the bands of the enabled freezes, and per day how many deploys an enabled freeze would have held."""

    month: str
    timezone: str
    today: date
    apps: list[CalendarApp]
    days: list[CalendarDay]
    freezes: list[FreezeView]
