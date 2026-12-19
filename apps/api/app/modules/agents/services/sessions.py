from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from app.core.db import DbSession
from app.core.errors import Conflict, Invalid, NotFound
from app.core.shared.clock import now
from app.modules.agents.models import AgentSession, AgentSessionEvent
from app.modules.agents.repositories import EventStore, SessionStore, SettingStore
from app.modules.agents.services.visibility import PROJECT, Lens
from app.schemas.common import Page

OPEN = ("running", "waiting")
CLOSED = ("done", "cancelled", "failed")
STATUSES = (*OPEN, *CLOSED)
MAX_LIMIT = 100
RECORDED = (
    "ci_run",
    "test_result",
    "note",
    "milestone",
    "review",
    "decision",
    "blocker",
)
FLOW = (
    "branch_created",
    "commit",
    "push",
    "pull_request_opened",
    "pull_request_merged",
    "issue_created",
)
KINDS = (*FLOW, *RECORDED)
IDLE = timedelta(minutes=10)
IDLE_LABEL = "10 minutes"
EXPIRED = f"closed automatically after {IDLE_LABEL} without activity"
EXPIRING = ("running",)


@dataclass(frozen=True)
class Target:
    """The app a session runs on, with the project and organization it belongs to."""

    organization_id: str
    project_id: str | None = None
    app_id: str | None = None


class SessionsService:
    def __init__(self, db: DbSession) -> None:
        self.store = SessionStore(db)
        self.events = EventStore(db)
        self.settings = SettingStore(db)

    def lens(self, project_id: str, viewer_id: str, maintainer: bool) -> Lens:
        row = self.settings.get(project_id)

        return Lens(row.visibility if row else PROJECT, viewer_id, maintainer)

    def expire(
        self, organization_id: str | None = None, app_id: str | None = None
    ) -> int:
        """Close as `done` every `running` session with no change nor event for `IDLE`, in one organization or app when given, with a note saying so."""
        moment = now()
        rows = self.store.stale(EXPIRING, moment - IDLE, organization_id, app_id)

        for row in rows:
            self.events.add(
                {
                    "session_id": row.id,
                    "app_id": row.app_id,
                    "actor_id": None,
                    "kind": "note",
                    "title": EXPIRED,
                }
            )
            self.store.update(
                row, {"status": "done", "summary": EXPIRED, "closed_at": moment}
            )

        return len(rows)

    def find(
        self,
        app_id: str,
        status: str | None = None,
        actor_id: str | None = None,
        limit: int = 50,
        lens: Lens | None = None,
    ) -> list[AgentSession]:
        """The app's sessions the viewer sees, newest first: `status` is one status, `open` or `closed`."""
        self.expire(app_id=app_id)

        if lens is not None:
            if lens.sees_none:
                return []

            only = lens.only

            if only is not None:
                if actor_id and actor_id != only:
                    return []

                actor_id = only

        return self.store.find(
            app_id, _statuses(status), actor_id, max(1, min(int(limit), MAX_LIMIT))
        )

    def of_organization(
        self,
        organization_id: str,
        status: str | None = None,
        actor_id: str | None = None,
        search: str | None = None,
        page: int = 1,
        per: int = 20,
    ) -> Page[AgentSession]:
        """The organization's sessions that belong to no app, newest first; `actor_id` keeps one person's."""
        self.expire(organization_id=organization_id)

        return self.store.of_organization(
            organization_id,
            _statuses(status),
            actor_id,
            (search or "").strip()[:100] or None,
            page,
            per,
        )

    def get_of_organization(
        self, organization_id: str, session_id: str, viewer_id: str | None = None
    ) -> AgentSession:
        """A session of the organization that belongs to no app; with `viewer_id`, only one that person opened."""
        self.expire(organization_id=organization_id)
        row = self.store.get_of_organization(organization_id, session_id)

        if row is None or (viewer_id is not None and row.actor_id != viewer_id):
            raise NotFound("agent session not found")

        return row

    def get(
        self, app_id: str, session_id: str, lens: Lens | None = None
    ) -> AgentSession:
        self.expire(app_id=app_id)
        row = self.store.get(app_id, session_id)

        if row is None or (lens is not None and not lens.sees(row.actor_id)):
            raise NotFound("agent session not found")

        return row

    def of_removed_app(
        self,
        organization_id: str,
        app_id: str,
        session_id: str,
        lens: Lens | None = None,
    ) -> AgentSession:
        """A session whose app `app_id` was removed since; 404 when the app still exists or the session is another app's."""
        row = self.store.get_of_organization(organization_id, session_id)

        hidden = lens is not None and row is not None and not lens.sees(row.actor_id)

        if row is None or row.app_id != app_id or hidden:
            raise NotFound("agent session not found")

        return row

    def open_on(self, app_id: str) -> int:
        """How many open sessions the app has."""
        return self.store.count_open(app_id, OPEN)

    def current(self, app_id: str, actor_id: str) -> str | None:
        """The id of the person's newest open session on the app, if any."""
        self.expire(app_id=app_id)
        found = self.store.find(app_id, OPEN, actor_id, 1)

        return found[0].id if found else None

    def create(
        self,
        target: Target,
        values: dict[str, Any],
        actor_id: str | None,
        actor_name: str | None,
    ) -> AgentSession:
        wanted = dict(values)
        started = _past(wanted.pop("started_at", None))

        return self.store.create(
            {
                **wanted,
                "created_at": started,
                "organization_id": target.organization_id,
                "project_id": target.project_id,
                "app_id": target.app_id,
                "actor_id": actor_id,
                "actor_name": actor_name,
                "status": "running",
            }
        )

    def update(self, row: AgentSession, values: dict[str, Any]) -> AgentSession:
        _open(row)

        return self.store.update(row, values)

    def close(
        self,
        row: AgentSession,
        status: str,
        summary: str | None,
        closed_at: datetime | None = None,
    ) -> AgentSession:
        """Close an open session; `closed_at` keeps a late close's real end, never before the start nor after now."""
        _open(row)

        if status not in CLOSED:
            raise Invalid(f"status must be one of {', '.join(CLOSED)}")

        ended = _past(closed_at) or now()

        return self.store.update(
            row,
            {
                "status": status,
                "summary": summary or None,
                "closed_at": max(ended, row.created_at),
            },
        )

    def attachable(self, app_id: str, session_id: str) -> AgentSession:
        """The open session an action on `app_id` names; 404 when it is not the app's, 409 once closed."""
        row = self.get(app_id, session_id)
        _open(row)

        return row

    def record(
        self,
        row: AgentSession,
        kind: str,
        title: str,
        actor_id: str | None,
        status: str | None = None,
        detail: str | None = None,
        url: str | None = None,
    ) -> AgentSessionEvent:
        """Attach an event to an open session and mark the session as changed."""
        _open(row)

        if kind not in KINDS:
            raise Invalid(f"kind must be one of {', '.join(KINDS)}")

        event = self.events.add(
            {
                "session_id": row.id,
                "app_id": row.app_id,
                "actor_id": actor_id,
                "kind": kind,
                "title": title,
                "status": status,
                "detail": detail,
                "url": url,
            }
        )
        self.store.update(row, {})

        return event

    def timeline(self, row: AgentSession) -> list[AgentSessionEvent]:
        return self.events.of(row.id)

    def activity(
        self, app_id: str, limit: int, lens: Lens | None = None
    ) -> list[dict[str, Any]]:
        """The app's sessions the viewer sees, and their events, as activity entries, newest first: `at`, `kind`, `title`, `status`, `detail`, `url`."""
        found: list[dict[str, Any]] = []

        if lens is not None and lens.sees_none:
            return found

        only = lens.only if lens is not None else None

        for row in self.store.find(app_id, actor_id=only, limit=limit):
            who = row.actor_name or "someone"
            found.append(
                {
                    "kind": "session",
                    "at": row.created_at,
                    "title": f"{who} started {row.provider}: {row.title}",
                    "status": row.status,
                    "detail": row.branch or row.issue,
                    "url": None,
                }
            )

            if row.closed_at is not None:
                found.append(
                    {
                        "kind": "session",
                        "at": row.closed_at,
                        "title": f"{who} closed {row.provider}: {row.title}",
                        "status": row.status,
                        "detail": None,
                        "url": None,
                    }
                )

        for event, row in self.events.latest_of_app(app_id, limit, only):
            found.append(
                {
                    "kind": "session_event",
                    "at": event.created_at,
                    "title": f"{row.provider} ({row.actor_name or 'someone'}): {event.title}",
                    "status": event.status or event.kind,
                    "detail": event.detail,
                    "url": event.url,
                }
            )

        found.sort(key=lambda e: e["at"], reverse=True)

        return found[:limit]

    @staticmethod
    def event_view(row: AgentSessionEvent) -> dict[str, Any]:
        return {
            "id": row.id,
            "session_id": row.session_id,
            "actor_id": row.actor_id,
            "kind": row.kind,
            "title": row.title,
            "status": row.status,
            "detail": row.detail,
            "url": row.url,
            "created_at": row.created_at,
        }

    @staticmethod
    def view(row: AgentSession) -> dict[str, Any]:
        return {
            "id": row.id,
            "project_id": row.project_id,
            "app_id": row.app_id,
            "actor_id": row.actor_id,
            "actor_name": row.actor_name,
            "provider": row.provider,
            "model": row.model,
            "issue": row.issue,
            "branch": row.branch,
            "repository": row.repository,
            "title": row.title,
            "status": row.status,
            "summary": row.summary,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
            "closed_at": row.closed_at,
        }


def _statuses(status: str | None) -> tuple[str, ...]:
    if not status:
        return ()

    if status == "open":
        return OPEN

    if status == "closed":
        return CLOSED

    if status not in STATUSES:
        raise Invalid(f"status must be open, closed or one of {', '.join(STATUSES)}")

    return (status,)


def _past(moment: datetime | None) -> datetime | None:
    """`moment` as naive UTC, never after now."""
    if moment is None:
        return None

    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc).replace(tzinfo=None)

    return min(moment, now())


def _open(row: AgentSession) -> None:
    if row.status in CLOSED:
        raise Conflict(f"the agent session is already closed ({row.status})")
