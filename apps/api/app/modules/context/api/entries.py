"""Context entries: short Markdown notes kept on a project or on one of its apps.

Whoever reads the project or the app reads its entries; creating and editing one takes `app.configure` there (developer or higher, a write token); deleting one also takes the maintainer role or higher. A token limited to one app changes only that app's entries."""

from fastapi import APIRouter, HTTPException, Query, Response

from action_platform.core.access import can
from app.api.dependencies import (
    CallerDep,
    OrgDep,
    ProjectDirectoryDep,
    app_of,
    project_of,
)
from app.modules.context.api.dependencies import ContextDep
from app.modules.context.schemas import (
    Entries,
    EntryChange,
    EntryRequest,
    EntryView,
    Proposals,
)
from app.modules.context.services import ContextService, Owner
from app.schemas.refs import OrganizationRef
from app.services.access.caller import Caller
from app.services.projects.directory import ProjectDirectory

router = APIRouter(prefix="/api/v1", tags=["management"])

PROJECT = "/projects/{project_id}/context"
APP = "/projects/{project_id}/apps/{app_id}/context"
WRITE = "app.configure"
DELETE = "project.manage"


def _owner(
    writes: ProjectDirectory,
    caller: Caller,
    org: OrganizationRef,
    project_id: str,
    app_id: str | None,
):
    """The project (and app) the entries belong to, when it exists for the caller (404 otherwise)."""
    project = project_of(writes, caller, org, project_id)

    if app_id is None:
        return project, Owner(org.id, project_id=project.id)

    app = app_of(writes, caller, project, app_id)

    return project, Owner(org.id, app_id=app.id)


def _may_write(caller: Caller, project, owner: Owner) -> tuple[bool, str]:
    ok, why = caller.may(project, WRITE)

    if ok and owner.app_id is None and caller.app_id:
        return False, "a token limited to one app cannot change the project's context"

    return ok, why


def _may_delete(caller: Caller, project, owner: Owner) -> tuple[bool, str]:
    ok, why = _may_write(caller, project, owner)

    if not ok:
        return ok, why

    role = caller.project_role(project)

    if not can(role, DELETE):
        return (
            False,
            f"your role on this project ({role or 'none'}) cannot delete context entries: maintainer or higher",
        )

    return True, ""


def _require(check: tuple[bool, str]) -> None:
    ok, why = check

    if not ok:
        raise HTTPException(403, why)


def _list(
    service: ContextService,
    caller: Caller,
    project,
    owner: Owner,
    q: str | None,
    tag: str | None,
) -> Entries:
    return Entries(
        items=[EntryView(**service.view(r)) for r in service.find(owner, q, tag)],
        can_write=_may_write(caller, project, owner)[0],
        can_delete=_may_delete(caller, project, owner)[0],
    )


def _create(
    service: ContextService,
    caller: Caller,
    project,
    owner: Owner,
    body: EntryRequest,
) -> EntryView:
    _require(_may_write(caller, project, owner))
    row = service.create(owner, body.title, body.body, body.tags, caller.user.id)

    return EntryView(**service.view(row))


def _change(
    service: ContextService,
    caller: Caller,
    project,
    owner: Owner,
    entry_id: str,
    body: EntryChange,
) -> EntryView:
    _require(_may_write(caller, project, owner))
    row = service.get(owner, entry_id)
    row = service.update(row, body.model_dump(exclude_unset=True), caller.user.id)

    return EntryView(**service.view(row))


def _delete(
    service: ContextService, caller: Caller, project, owner: Owner, entry_id: str
) -> Response:
    _require(_may_delete(caller, project, owner))
    service.delete(service.get(owner, entry_id))

    return Response(status_code=204)


@router.get(PROJECT)
def list_project_context(
    project_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ContextDep,
    q: str | None = Query(default=None, max_length=200),
    tag: str | None = Query(default=None, max_length=32),
) -> Entries:
    """The project's entries, last changed first: `q` matches the title or the body (case-insensitive), `tag` one of the tags."""
    project, owner = _owner(writes, caller, org, project_id, None)

    return _list(service, caller, project, owner, q, tag)


@router.post(PROJECT, status_code=201)
def create_project_context(
    project_id: str,
    body: EntryRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ContextDep,
) -> EntryView:
    """Add an entry to the project; 413 (`context_too_large`) when the body is over 8 KB."""
    project, owner = _owner(writes, caller, org, project_id, None)

    return _create(service, caller, project, owner, body)


@router.get(PROJECT + "/{entry_id}")
def get_project_context(
    project_id: str,
    entry_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ContextDep,
) -> EntryView:
    _, owner = _owner(writes, caller, org, project_id, None)

    return EntryView(**service.view(service.get(owner, entry_id)))


@router.patch(PROJECT + "/{entry_id}")
def change_project_context(
    project_id: str,
    entry_id: str,
    body: EntryChange,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ContextDep,
) -> EntryView:
    """Change the title, the body or the tags of a project entry."""
    project, owner = _owner(writes, caller, org, project_id, None)

    return _change(service, caller, project, owner, entry_id, body)


@router.delete(PROJECT + "/{entry_id}", status_code=204)
def delete_project_context(
    project_id: str,
    entry_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ContextDep,
) -> Response:
    project, owner = _owner(writes, caller, org, project_id, None)

    return _delete(service, caller, project, owner, entry_id)


@router.get(APP)
def list_app_context(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ContextDep,
    q: str | None = Query(default=None, max_length=200),
    tag: str | None = Query(default=None, max_length=32),
) -> Entries:
    """The app's entries, last changed first: `q` matches the title or the body (case-insensitive), `tag` one of the tags."""
    project, owner = _owner(writes, caller, org, project_id, app_id)

    return _list(service, caller, project, owner, q, tag)


@router.post(APP, status_code=201)
def create_app_context(
    project_id: str,
    app_id: str,
    body: EntryRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ContextDep,
) -> EntryView:
    """Add an entry to the app; 413 (`context_too_large`) when the body is over 8 KB."""
    project, owner = _owner(writes, caller, org, project_id, app_id)

    return _create(service, caller, project, owner, body)


@router.get(APP + "/proposals")
def list_app_context_proposals(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ContextDep,
) -> Proposals:
    """The entries agent sessions proposed for the app, newest first; none is in the app's context until a person saves it."""
    project, owner = _owner(writes, caller, org, project_id, app_id)

    return Proposals(
        items=[EntryView(**service.view(r)) for r in service.proposals(owner)],
        can_write=_may_write(caller, project, owner)[0],
    )


@router.post(APP + "/proposals/{entry_id}/save")
def save_app_context_proposal(
    project_id: str,
    app_id: str,
    entry_id: str,
    body: EntryChange,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ContextDep,
) -> EntryView:
    """Save a proposed entry into the app's context, with the title, body or tags given here in place of the proposed ones."""
    project, owner = _owner(writes, caller, org, project_id, app_id)
    _require(_may_write(caller, project, owner))
    row = service.save(
        service.proposal(owner, entry_id),
        body.model_dump(exclude_unset=True),
        caller.user.id,
    )

    return EntryView(**service.view(row))


@router.delete(APP + "/proposals/{entry_id}", status_code=204)
def discard_app_context_proposal(
    project_id: str,
    app_id: str,
    entry_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ContextDep,
) -> Response:
    """Discard a proposed entry; it never reaches the app's context."""
    project, owner = _owner(writes, caller, org, project_id, app_id)
    _require(_may_write(caller, project, owner))
    service.delete(service.proposal(owner, entry_id))

    return Response(status_code=204)


@router.get(APP + "/{entry_id}")
def get_app_context(
    project_id: str,
    app_id: str,
    entry_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ContextDep,
) -> EntryView:
    _, owner = _owner(writes, caller, org, project_id, app_id)

    return EntryView(**service.view(service.get(owner, entry_id)))


@router.patch(APP + "/{entry_id}")
def change_app_context(
    project_id: str,
    app_id: str,
    entry_id: str,
    body: EntryChange,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ContextDep,
) -> EntryView:
    """Change the title, the body or the tags of an app entry."""
    project, owner = _owner(writes, caller, org, project_id, app_id)

    return _change(service, caller, project, owner, entry_id, body)


@router.delete(APP + "/{entry_id}", status_code=204)
def delete_app_context(
    project_id: str,
    app_id: str,
    entry_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ContextDep,
) -> Response:
    project, owner = _owner(writes, caller, org, project_id, app_id)

    return _delete(service, caller, project, owner, entry_id)
