"""Rows a route needs to find or shape before answering."""

from fastapi import HTTPException

from action_platform.core.access import ROLE_LABELS
from app.schemas import integrations as hosts, organization
from app.services.access.caller import Caller
from app.services.entities import Organization
from app.services.projects.directory import ProjectDirectory


def team_role(team_id: str, name: str, role: str) -> organization.TeamRole:
    return organization.TeamRole(
        id=team_id, name=name, role=role, role_label=ROLE_LABELS.get(role, role)
    )


def org_dict(organization: Organization) -> dict:
    return {"id": organization.id, "name": organization.name, "slug": organization.slug}


def host_row(host) -> hosts.HostRow:
    return hosts.HostRow(
        id=host.id,
        kind=host.kind,
        name=host.name,
        base_url=host.base_url,
        username=host.username,
        default_owner=host.default_owner,
        auth_kind=host.auth_kind,
        login=host.login,
        created_at=host.created_at,
    )


def project_of(
    writes: ProjectDirectory,
    caller: Caller,
    org: Organization,
    project_id: str,
    permission: str | None = None,
    narrowed: bool = True,
):
    """The project, when it exists for the caller (404 otherwise, so a name never leaks), and when their role on it and the token allow `permission` (403); `narrowed=False` also refuses a token limited to one project or app."""
    project = writes.project(org.id, project_id)

    if project is None or not caller.reaches(project):
        raise HTTPException(404, "project not found")

    ok, why = caller.may(project, permission)

    if not ok:
        raise HTTPException(403, why)

    if not narrowed and (caller.project_id or caller.app_id):
        raise HTTPException(
            403, "a token limited to a project or app cannot manage the project"
        )

    return project


def app_of(writes: ProjectDirectory, caller: Caller, project, app_id: str):
    app = writes.app(project.id, app_id)

    if app is None or not caller.reaches(project, app.id):
        raise HTTPException(404, "app not found")

    return app
