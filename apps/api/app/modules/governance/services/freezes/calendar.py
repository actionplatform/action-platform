"""The calendar: a month in the organization's zone, Monday first, with the production deploys each day saw per app and the freezes that fall on it."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

from app.core.db import DbSession
from app.core.errors import Invalid, NotFound
from app.core.shared.clock import now
from app.modules.governance.models import Freeze
from app.modules.governance.repositories.freezes import CalendarReads
from app.modules.governance.services.freezes.service import FreezesService
from app.modules.governance.services.freezes.windows import (
    DAY,
    Window,
    bands,
    local_of,
    utc_of,
)


def month_of(value: str | None, today: date) -> date:
    """The first day of the month `value` names (`YYYY-MM`), this month when absent."""
    if not value:
        return today.replace(day=1)

    try:
        found = datetime.strptime(value, "%Y-%m").date()
    except ValueError as e:
        raise Invalid("month is YYYY-MM") from e

    if not 1970 <= found.year <= 9999:
        raise Invalid("month is YYYY-MM")

    return found


def grid(first: date) -> list[date]:
    """Every day of the weeks the month of `first` touches, Monday to Sunday."""
    start = first - timedelta(days=first.weekday())
    following = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    end = following + timedelta(days=(7 - following.weekday()) % 7)

    return [start + timedelta(days=i) for i in range((end - start).days)]


class CalendarService:
    def __init__(self, db: DbSession) -> None:
        self.freezes = FreezesService(db)
        self.reads = CalendarReads(db)

    def month(
        self,
        organization_id: str,
        project_ids: list[str],
        freezes: list[Freeze],
        month: str | None = None,
        app_id: str | None = None,
        moment: datetime | None = None,
    ) -> dict[str, Any]:
        """The month: each day's production deploys per app (count, last version) over `project_ids`, the bands of the enabled `freezes`, and how many of its deploys an enabled freeze would have held."""
        zone = self.freezes.zone(organization_id)
        today = local_of(moment or now(), zone).date()
        first = month_of(month, today)
        days = grid(first)
        apps = self.reads.apps_of(project_ids)

        if app_id is not None and app_id not in {a.id for a in apps}:
            raise NotFound("app not found")

        windows = [self.freezes.window(f) for f in freezes if f.enabled]
        drawn = [w for w in windows if self._reaches(w, app_id, apps)]
        shipped = self.reads.production_deploys(
            project_ids,
            utc_of(datetime.combine(days[0], time()), zone),
            utc_of(datetime.combine(days[-1], time()) + DAY, zone),
            app_id,
        )
        per_day: dict[date, dict[str, dict[str, Any]]] = {d: {} for d in days}
        held: dict[date, int] = dict.fromkeys(days, 0)
        names = {a.id: a.name for a in apps}

        for deploy in shipped:
            local = local_of(deploy.at, zone)
            day = local.date()

            if day not in per_day:
                continue

            row = per_day[day].setdefault(
                deploy.app_id,
                {
                    "app_id": deploy.app_id,
                    "app": names.get(deploy.app_id, deploy.app_id),
                    "project_id": deploy.project_id,
                    "count": 0,
                },
            )
            row["count"] += 1
            row["last_version"] = deploy.version
            row["last_at"] = deploy.at

            if any(
                w.covers(deploy.app_id, deploy.project_id, deploy.criticality)
                and w.occurrence_at(local) is not None
                for w in windows
            ):
                held[day] += 1

        return {
            "month": first.strftime("%Y-%m"),
            "timezone": self.freezes.timezone(organization_id),
            "today": today,
            "apps": [
                {"id": a.id, "name": a.name, "project_id": a.project_id} for a in apps
            ],
            "days": [
                {
                    "date": d,
                    "in_month": d.month == first.month,
                    "deploys": sorted(per_day[d].values(), key=lambda r: r["app"]),
                    "freezes": [
                        {
                            "freeze_id": b.freeze_id,
                            "name": b.name,
                            "starts": b.starts,
                            "ends": b.ends,
                        }
                        for w in drawn
                        for b in bands(w, d)
                    ],
                    "held": held[d],
                }
                for d in days
            ],
        }

    @staticmethod
    def _reaches(window: Window, app_id: str | None, apps: list[Any]) -> bool:
        """Whether the band of `window` belongs on a calendar filtered to `app_id`."""
        if app_id is None:
            return True

        project = next((a.project_id for a in apps if a.id == app_id), None)

        return (window.project_id is None or window.project_id == project) and (
            not window.app_ids or app_id in window.app_ids
        )
