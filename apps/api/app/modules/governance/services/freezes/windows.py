"""When a freeze holds: its occurrences in wall-clock time of the organization's zone, which deploys it covers, and how it falls on each day."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone, tzinfo

REPEATS = ("none", "weekly")
WEEK = timedelta(days=7)
DAY = timedelta(days=1)


def local_of(moment: datetime, zone: tzinfo) -> datetime:
    """`moment` (naive UTC) as the wall-clock time of `zone`, naive."""
    return moment.replace(tzinfo=timezone.utc).astimezone(zone).replace(tzinfo=None)


def utc_of(local: datetime, zone: tzinfo) -> datetime:
    """The wall-clock time `local` of `zone` as naive UTC."""
    return local.replace(tzinfo=zone).astimezone(timezone.utc).replace(tzinfo=None)


@dataclass(frozen=True)
class Window:
    id: str
    name: str
    starts_at: datetime
    ends_at: datetime
    repeat: str = "none"
    criticalities: frozenset[str] = frozenset()
    app_ids: frozenset[str] = frozenset()
    project_id: str | None = None
    enabled: bool = True

    @property
    def length(self) -> timedelta:
        return self.ends_at - self.starts_at

    def covers(self, app_id: str, project_id: str, criticality: str) -> bool:
        """Whether a deploy of `app_id` (of `project_id`) to a scope of `criticality` is one this freeze holds, whenever it is on."""
        return (
            self.enabled
            and (self.project_id is None or self.project_id == project_id)
            and criticality in self.criticalities
            and (not self.app_ids or app_id in self.app_ids)
        )

    def occurrence_at(self, local: datetime) -> tuple[datetime, datetime] | None:
        """The occurrence holding at wall-clock `local`, None when none does."""
        if local < self.starts_at:
            return None

        start = self.starts_at

        if self.repeat == "weekly":
            start += WEEK * ((local - self.starts_at) // WEEK)

        end = start + self.length

        return (start, end) if local < end else None

    def occurrences(
        self, since: datetime, until: datetime
    ) -> list[tuple[datetime, datetime]]:
        """Every occurrence overlapping [since, until), in wall-clock time."""
        if self.repeat != "weekly":
            return (
                [(self.starts_at, self.ends_at)]
                if self.starts_at < until and self.ends_at > since
                else []
            )

        first = max(0, (since - self.ends_at) // WEEK)
        found = []
        start = self.starts_at + WEEK * first

        while start < until:
            end = start + self.length

            if end > since:
                found.append((start, end))

            start += WEEK

        return found

    def until(self, local: datetime) -> datetime | None:
        """When the hold in force at `local` lifts, wall-clock; None when it does not hold then."""
        found = self.occurrence_at(local)

        return found[1] if found else None


@dataclass(frozen=True)
class Band:
    """How one occurrence falls on a day: `starts` when it begins that day, `ends` when it lifts that day; neither means all day."""

    freeze_id: str
    name: str
    starts: str | None
    ends: str | None


def bands(window: Window, day: date) -> list[Band]:
    since = datetime.combine(day, time())
    until = since + DAY

    return [
        Band(
            window.id,
            window.name,
            start.strftime("%H:%M") if start > since else None,
            end.strftime("%H:%M") if end < until else None,
        )
        for start, end in window.occurrences(since, until)
    ]


def holding(
    windows: list[Window],
    app_id: str,
    project_id: str,
    criticality: str,
    moment: datetime,
    zone: tzinfo,
) -> list[Window]:
    """The windows that hold a deploy of `app_id` to a scope of `criticality` at `moment` (naive UTC)."""
    local = local_of(moment, zone)

    return [
        w
        for w in windows
        if w.covers(app_id, project_id, criticality)
        and w.occurrence_at(local) is not None
    ]
