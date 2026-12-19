"""Agent sessions: a coding agent's run on one app, registered by the person who drives it.

Whoever reads the app reads its sessions; opening, changing and closing one takes `app.flow` (developer or higher, a write token). Only the person who opened a session, or a maintainer or higher, changes or closes it."""

from dataclasses import dataclass
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from action_platform.core.access import can
from app.api.dependencies import (
    CallerDep,
    OrgDep,
    ProjectDirectoryDep,
    app_of,
    project_of,
)
from app.core.db.models import App, Project
from app.core.shared.people import label
from app.modules.agents.api.dependencies import ContextDep, SessionsDep
from app.modules.agents.models import AgentSession
from app.modules.agents.schemas import (
    EventRequest,
    Events,
    EventView,
    SessionChange,
    SessionClose,
    SessionRequest,
    Sessions,
    SessionView,
)
from app.modules.agents.services import Lens, SessionsService, Target
from app.modules.context import Owner
from app.schemas.refs import OrganizationRef
from app.services.access.caller import Caller
from app.services.projects.directory import ProjectDirectory

router = APIRouter(prefix="/api/v1", tags=["management"])

BASE = "/projects/{project_id}/apps/{app_id}/agent-sessions"
WRITE = "app.flow"
MANAGE = "project.manage"


def _require(check: tuple[bool, str]) -> None:
    ok, why = check

    if not ok:
        raise HTTPException(403, why)


def _may_change(caller: Caller, project, actor_id: str | None) -> tuple[bool, str]:
    ok, why = caller.may(project, WRITE)

    if not ok or actor_id == caller.user.id:
        return ok, why

    if can(caller.project_role(project), MANAGE):
        return True, ""

    return False, "only the person who opened the session, or a maintainer, changes it"


def _lens(caller: Caller, project, service: SessionsService) -> Lens:
    maintainer = can(caller.project_role(project), MANAGE)

    return service.lens(project.id, caller.user.id, maintainer)


@dataclass(frozen=True)
class Found:
    """A session reached through its app's route; `app` is None once the app was removed."""

    project: Project
    app: App | None
    row: AgentSession

    def view(self, **extra: Any) -> SessionView:
        return SessionView(
            **SessionsService.view(self.row), app_removed=self.app is None, **extra
        )


def _find(
    writes: ProjectDirectory,
    caller: Caller,
    org: OrganizationRef,
    project_id: str,
    app_id: str,
    session_id: str,
    service: SessionsService,
    seen: bool = False,
) -> Found:
    project = project_of(writes, caller, org, project_id)
    lens = _lens(caller, project, service) if seen else None

    if writes.app(project.id, app_id) is None and caller.reaches(project, app_id):
        row = service.of_removed_app(org.id, app_id, session_id, lens)

        if row.project_id != project.id:
            raise HTTPException(404, "agent session not found")

        return Found(project, None, row)

    app = app_of(writes, caller, project, app_id)

    return Found(project, app, service.get(app.id, session_id, lens))


@router.get(BASE)
def list_agent_sessions(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: SessionsDep,
    status: str | None = Query(default=None, max_length=16),
    actor: str | None = Query(default=None, max_length=36),
    limit: int = 50,
) -> Sessions:
    """The app's agent sessions the caller may see under the project's visibility setting, newest first: `status` is one status, `open` or `closed`; `actor` a person's id, or `me`."""
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)
    actor_id = caller.user.id if actor == "me" else actor
    rows = service.find(
        app.id, status, actor_id, limit, _lens(caller, project, service)
    )

    return Sessions(
        items=[SessionView(**SessionsService.view(r)) for r in rows],
        can_write=caller.may(project, WRITE)[0],
    )


@router.post(BASE, status_code=201)
def create_agent_session(
    project_id: str,
    app_id: str,
    body: SessionRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: SessionsDep,
) -> SessionView:
    """Open a session for the token's person; it starts `running`."""
    project = project_of(writes, caller, org, project_id, WRITE)
    app = app_of(writes, caller, project, app_id)
    row = service.create(
        Target(org.id, project.id, app.id),
        body.model_dump(),
        caller.user.id,
        label(caller.user),
    )

    return SessionView(**SessionsService.view(row))


@router.get(BASE + "/{session_id}")
def get_agent_session(
    project_id: str,
    app_id: str,
    session_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: SessionsDep,
) -> SessionView:
    return _find(
        writes, caller, org, project_id, app_id, session_id, service, True
    ).view()


@router.patch(BASE + "/{session_id}")
def update_agent_session(
    project_id: str,
    app_id: str,
    session_id: str,
    body: SessionChange,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: SessionsDep,
) -> SessionView:
    """Change an open session: `running` or `waiting`, its title, branch or issue; 409 once closed."""
    found = _find(writes, caller, org, project_id, app_id, session_id, service)
    _require(_may_change(caller, found.project, found.row.actor_id))
    service.update(found.row, body.model_dump(exclude_unset=True, exclude_none=True))

    return found.view()


@router.post(BASE + "/{session_id}/close")
def close_agent_session(
    project_id: str,
    app_id: str,
    session_id: str,
    body: SessionClose,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: SessionsDep,
    context: ContextDep,
) -> SessionView:
    """Close a session as `done`, `cancelled` or `failed`, with an optional Markdown `summary`; 409 when it is already closed. A summary becomes a proposed context entry of the app (`proposal_id`), which reaches the app's context only once a person saves it."""
    found = _find(writes, caller, org, project_id, app_id, session_id, service)
    _require(_may_change(caller, found.project, found.row.actor_id))
    row = service.close(found.row, body.status, body.summary, body.closed_at)
    proposal = None

    if row.summary and found.app is not None:
        proposal = context.propose(
            Owner(org.id, app_id=found.app.id),
            f"Agent session: {row.title}"[:200],
            row.summary,
            caller.user.id,
            row.id,
        ).id

    return found.view(proposal_id=proposal)


@router.get(BASE + "/{session_id}/events")
def list_agent_session_events(
    project_id: str,
    app_id: str,
    session_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: SessionsDep,
) -> Events:
    """The session's timeline, oldest first: branches, commits, pushes, pull requests, CI runs, test results and notes."""
    found = _find(writes, caller, org, project_id, app_id, session_id, service, True)

    return Events(
        items=[
            EventView(**SessionsService.event_view(e))
            for e in service.timeline(found.row)
        ]
    )


@router.post(BASE + "/{session_id}/events", status_code=201)
def record_agent_session_event(
    project_id: str,
    app_id: str,
    session_id: str,
    body: EventRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: SessionsDep,
) -> EventView:
    """Record a CI run, a test result, a note, a milestone, a review, a decision or a blocker on an open session; 409 once closed."""
    found = _find(writes, caller, org, project_id, app_id, session_id, service)
    _require(_may_change(caller, found.project, found.row.actor_id))
    event = service.record(
        found.row,
        body.kind,
        body.title,
        caller.user.id,
        body.status,
        body.detail,
        body.url,
    )

    return EventView(**SessionsService.event_view(event))
