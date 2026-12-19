"""Agent sessions that belong to the organization alone: a coding agent run outside any app of the platform, or on an app removed since (`app_removed`).

Every member opens, reads and closes their own with a write token; owners and admins read and close everyone's. Nothing here reaches another organization."""

from fastapi import APIRouter, HTTPException, Query

from action_platform.core.access import scope_allows
from app.api.dependencies import CallerDep, OrgDep
from app.core.shared.people import label
from app.modules.agents.api.dependencies import SessionsDep
from app.modules.agents.models import AgentSession
from app.modules.agents.schemas import (
    EventRequest,
    Events,
    EventView,
    SessionClose,
    SessionPage,
    SessionRequest,
    SessionView,
)
from app.modules.agents.services import SessionsService, Target
from app.schemas.refs import OrganizationRef
from app.services.access.caller import Caller

router = APIRouter(prefix="/api/v1", tags=["management"])

BASE = "/agent-sessions"
WRITE = "app.flow"


def _member(caller: Caller, org: OrganizationRef) -> None:
    if caller.role_in(org.id) is None or not caller.acts_in(org.id):
        raise HTTPException(404, "organization not found")


def _writes(caller: Caller) -> bool:
    return caller.scope is None or scope_allows(caller.scope, WRITE)


def _viewer(caller: Caller, org: OrganizationRef) -> str | None:
    """None when the caller sees every session of the organization, else the person whose sessions they see."""
    return None if caller.is_admin(org.id) else caller.user.id


def _changeable(caller: Caller, actor_id: str | None, organization_id: str) -> None:
    if not _writes(caller):
        raise HTTPException(
            403,
            f"the token's scope ({' '.join(caller.scope or [])}) does not allow {WRITE}",
        )

    if caller.project_id or caller.app_id:
        raise HTTPException(
            403,
            "a token limited to a project or app cannot change organization sessions",
        )

    if (
        actor_id is not None
        and actor_id != caller.user.id
        and not caller.is_admin(organization_id)
    ):
        raise HTTPException(
            403, "only the person who opened the session, or an admin, changes it"
        )


def _view(row: AgentSession) -> SessionView:
    return SessionView(**SessionsService.view(row), app_removed=row.app_id is not None)


@router.get(BASE)
def list_organization_agent_sessions(
    org: OrgDep,
    caller: CallerDep,
    service: SessionsDep,
    status: str | None = Query(default=None, max_length=16),
    q: str | None = Query(default=None, max_length=100),
    page: int = 1,
    per: int = 20,
) -> SessionPage:
    """The organization's sessions outside any app, newest first, one page at a time: a member sees their own, owners and admins everyone's; `q` searches title, branch, repository, agent and person."""
    _member(caller, org)
    found = service.of_organization(org.id, status, _viewer(caller, org), q, page, per)

    return SessionPage(
        items=[_view(r) for r in found.items],
        total=found.total,
        page=found.page,
        per=found.per,
        can_write=_writes(caller) and not (caller.project_id or caller.app_id),
    )


@router.post(BASE, status_code=201)
def create_organization_agent_session(
    body: SessionRequest,
    org: OrgDep,
    caller: CallerDep,
    service: SessionsDep,
) -> SessionView:
    """Open a session of the organization for the token's person, outside any app; it starts `running`."""
    _member(caller, org)

    if not _writes(caller) or caller.project_id or caller.app_id:
        raise HTTPException(
            403,
            "opening an organization session takes a write token for the organization",
        )

    row = service.create(
        Target(org.id), body.model_dump(), caller.user.id, label(caller.user)
    )

    return _view(row)


@router.get(BASE + "/{session_id}")
def get_organization_agent_session(
    session_id: str,
    org: OrgDep,
    caller: CallerDep,
    service: SessionsDep,
) -> SessionView:
    _member(caller, org)
    row = service.get_of_organization(org.id, session_id, _viewer(caller, org))

    return _view(row)


@router.post(BASE + "/{session_id}/close")
def close_organization_agent_session(
    session_id: str,
    body: SessionClose,
    org: OrgDep,
    caller: CallerDep,
    service: SessionsDep,
) -> SessionView:
    """Close a session as `done`, `cancelled` or `failed`; 409 when it is already closed."""
    _member(caller, org)
    row = service.get_of_organization(org.id, session_id, _viewer(caller, org))
    _changeable(caller, row.actor_id, row.organization_id)
    row = service.close(row, body.status, body.summary, body.closed_at)

    return _view(row)


@router.get(BASE + "/{session_id}/events")
def list_organization_agent_session_events(
    session_id: str,
    org: OrgDep,
    caller: CallerDep,
    service: SessionsDep,
) -> Events:
    """The session's timeline, oldest first."""
    _member(caller, org)
    row = service.get_of_organization(org.id, session_id, _viewer(caller, org))

    return Events(
        items=[
            EventView(**SessionsService.event_view(e)) for e in service.timeline(row)
        ]
    )


@router.post(BASE + "/{session_id}/events", status_code=201)
def record_organization_agent_session_event(
    session_id: str,
    body: EventRequest,
    org: OrgDep,
    caller: CallerDep,
    service: SessionsDep,
) -> EventView:
    """Record a CI run, a test result or a note on an open session; 409 once closed."""
    _member(caller, org)
    row = service.get_of_organization(org.id, session_id, _viewer(caller, org))
    _changeable(caller, row.actor_id, row.organization_id)
    event = service.record(
        row,
        body.kind,
        body.title,
        caller.user.id,
        body.status,
        body.detail,
        body.url,
    )

    return EventView(**SessionsService.event_view(event))
