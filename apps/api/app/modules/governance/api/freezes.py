"""Freezes and the calendar: the windows during which production deploys are held, and the month of production deploys and freezes.

An organization-wide freeze takes `org.manage` to create, change or delete; a project's freeze takes `project.manage` on that project. Everyone in the organization reads the organization-wide ones; a project's freeze exists only for whoever reaches the project."""

from typing import Any

from fastapi import APIRouter, HTTPException, Response

from app.api.dependencies import (
    CallerDep,
    OrgDep,
    ProjectDirectoryDep,
    allowed,
    project_of,
)
from app.modules.governance.api.dependencies import CalendarDep, FreezesDep
from app.modules.governance.schemas import freezes as schemas
from app.schemas.refs import OrganizationRef
from app.services.access.caller import Caller
from app.services.projects.directory import ProjectDirectory

router = APIRouter(prefix="/api/v1", tags=["management"])


def _reached(writes: ProjectDirectory, caller: Caller, org: OrganizationRef) -> list:
    return [p for p in writes.projects_of(org.id) if caller.reaches(p)]


def _manages_organization(caller: Caller, org: OrganizationRef) -> bool:
    ok, _ = caller.allows(org.id, "org.manage")

    return ok and not (caller.project_id or caller.app_id)


def _manageable(projects: list, caller: Caller) -> set[str]:
    return {p.id for p in projects if caller.may(p, "project.manage")[0]}


def _visible(freezes: list[Any], projects: list) -> list[Any]:
    seen = {p.id for p in projects}

    return [f for f in freezes if f.project_id is None or f.project_id in seen]


def _views(
    service: FreezesDep,
    rows: list[Any],
    caller: Caller,
    org: OrganizationRef,
    manageable: set[str],
) -> list[schemas.FreezeView]:
    organization = _manages_organization(caller, org)

    return [
        schemas.FreezeView(
            **service.view(row),
            can_edit=organization
            if row.project_id is None
            else row.project_id in manageable,
        )
        for row in rows
    ]


def _editable(
    service: FreezesDep,
    writes: ProjectDirectory,
    caller: Caller,
    org: OrganizationRef,
    freeze_id: str,
) -> Any:
    """The freeze, when it exists for the caller (404 otherwise) and they may change it: `org.manage` for an organization-wide one, `project.manage` on its project."""
    row = service.get(org.id, freeze_id)

    if row.project_id is None:
        allowed(caller, org, "org.manage")
    else:
        try:
            project_of(writes, caller, org, row.project_id, "project.manage")
        except HTTPException as e:
            if e.status_code == 404:
                raise HTTPException(404, "freeze not found") from e

            raise

    return row


@router.get("/freezes")
def list_freezes(
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: FreezesDep,
) -> schemas.Freezes:
    """The organization-wide freezes and those of the projects the caller reaches, with the zone they are read in."""
    projects = _reached(writes, caller, org)
    manageable = _manageable(projects, caller)

    return schemas.Freezes(
        timezone=service.timezone(org.id),
        items=_views(
            service, _visible(service.of(org.id), projects), caller, org, manageable
        ),
        can_create_organization=_manages_organization(caller, org),
        manageable_projects=sorted(manageable),
    )


@router.post("/freezes", status_code=201)
def create_freeze(
    body: schemas.FreezeRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: FreezesDep,
) -> schemas.FreezeView:
    """A freeze window: organization-wide (`org.manage`), or for `project_id` (`project.manage` there)."""
    if body.project_id is None:
        allowed(caller, org, "org.manage")
    else:
        project_of(writes, caller, org, body.project_id, "project.manage")

    row = service.create(
        org.id, body.project_id, body.model_dump(exclude={"project_id"}), caller.user.id
    )

    return schemas.FreezeView(**service.view(row), can_edit=True)


@router.patch("/freezes/{freeze_id}")
def change_freeze(
    freeze_id: str,
    body: schemas.FreezeChange,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: FreezesDep,
) -> schemas.FreezeView:
    """Change a freeze — its window, what it holds, or its on/off switch (`enabled`)."""
    row = _editable(service, writes, caller, org, freeze_id)
    row = service.update(row, body.model_dump(exclude_unset=True))

    return schemas.FreezeView(**service.view(row), can_edit=True)


@router.delete("/freezes/{freeze_id}", status_code=204)
def delete_freeze(
    freeze_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: FreezesDep,
) -> Response:
    service.delete(_editable(service, writes, caller, org, freeze_id))

    return Response(status_code=204)


@router.get("/calendar")
def calendar(
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: FreezesDep,
    months: CalendarDep,
    month: str | None = None,
    app: str | None = None,
) -> schemas.Calendar:
    """A month (`YYYY-MM`, this month by default), Monday first, in the organization's time zone: the production deploys of the projects the caller reaches per day and app (only `app` when given), the freezes falling on each day, and how many deploys an enabled freeze would have held."""
    projects = _reached(writes, caller, org)
    visible = _visible(service.of(org.id), projects)
    app = app or caller.app_id

    if caller.app_id and app != caller.app_id:
        raise HTTPException(404, "app not found")

    found = months.month(org.id, [p.id for p in projects], visible, month, app)

    return schemas.Calendar(
        **found,
        freezes=_views(service, visible, caller, org, _manageable(projects, caller)),
    )
