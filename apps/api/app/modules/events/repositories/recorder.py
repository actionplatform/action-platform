"""Platform events from the rows each flush writes, in the same transaction: a change that rolls back leaves no event."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import event, insert, inspect, select
from sqlalchemy.orm import Session

from app.core.db.models import App, Project
from app.core.shared.clock import now
from app.modules.events.models import PlatformEvent

CLOSED_SESSION = frozenset({"done", "cancelled", "failed"})


@dataclass(frozen=True)
class Watched:
    subject: str
    status: str
    title: str
    every_change: bool = False


WATCHED: dict[str, Watched] = {
    "agent_session": Watched("session", "status", "title", every_change=True),
    "pull_request": Watched("pull_request", "state", "title"),
    "ci_run": Watched("ci_run", "status", "name"),
    "deployment": Watched("deployment", "status", "target"),
    "approval_request": Watched("approval", "status", "title"),
}


def _watched(row: Any) -> Watched | None:
    return WATCHED.get(getattr(row, "__tablename__", ""))


def _change(session: Session, row: Any, watched: Watched) -> str | None:
    """`updated`, `closed` for a session reaching a closed status, or None when nothing the stream follows changed."""
    status = inspect(row).attrs[watched.status].history

    if watched.subject == "session" and status.has_changes():
        return "closed" if row.status in CLOSED_SESSION else "updated"

    if watched.every_change and session.is_modified(row):
        return "updated"

    return "updated" if status.has_changes() else None


def _places(session: Session, app_ids: set[str]) -> dict[str, tuple[str, str]]:
    """app id → (organization id, project id)."""
    if not app_ids:
        return {}

    rows = session.connection().execute(
        select(App.id, Project.organization_id, Project.id)
        .join(Project, Project.id == App.project_id)
        .where(App.id.in_(app_ids))
    )

    return {app_id: (org_id, project_id) for app_id, org_id, project_id in rows}


def _values(
    row: Any, watched: Watched, change: str, places: dict[str, tuple[str, str]]
) -> dict[str, Any] | None:
    app_id = getattr(row, "app_id", None)
    organization_id = getattr(row, "organization_id", None)
    project_id = getattr(row, "project_id", None)

    if organization_id is None and app_id in places:
        organization_id, project_id = places[app_id]

    if organization_id is None:
        return None

    title = getattr(row, watched.title, None)

    return {
        "organization_id": organization_id,
        "project_id": project_id,
        "app_id": app_id,
        "kind": f"{watched.subject}.{change}",
        "subject_id": row.id,
        "status": getattr(row, watched.status, None),
        "title": None if title is None else str(title)[:500],
        "created_at": now(),
    }


def record(session: Session, _context: Any) -> None:
    """The after-flush hook: one event per watched row created, or changed in what the stream follows."""
    changes: list[tuple[Any, Watched, str]] = []

    for row in session.new:
        watched = _watched(row)

        if watched is not None:
            changes.append((row, watched, "created"))

    for row in session.dirty:
        watched = _watched(row)
        change = None if watched is None else _change(session, row, watched)

        if watched is not None and change is not None:
            changes.append((row, watched, change))

    if not changes:
        return

    places = _places(
        session,
        {
            row.app_id
            for row, _, _ in changes
            if getattr(row, "organization_id", None) is None
            and getattr(row, "app_id", None)
        },
    )
    values = [v for c in changes if (v := _values(*c, places)) is not None]

    if values:
        session.connection().execute(insert(PlatformEvent), values)


def install() -> None:
    """Record events from every session; calling it again changes nothing."""
    if not event.contains(Session, "after_flush", record):
        event.listen(Session, "after_flush", record)
