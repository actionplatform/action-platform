"""The caller: who they are, what they may do, the organizations they belong to, and tokens for CLI and MCP."""

from fastapi import APIRouter

from action_platform.core.access import (
    ROLE_LABELS,
    catalog,
    grantable_scopes,
    grants_of,
)
from app.api.dependencies import (
    AuthDep,
    CallerDep,
    OrganizationHeader,
    ProjectDirectoryDep,
    org_dict,
    requested_org,
    team_role,
)
from app.schemas import common, organization as schemas
from app.services.briefs import MIN_CLIENT_VERSION
from app.services.organization.sessions import TokenMinter

router = APIRouter(prefix="/api/v1", tags=["identity"])


def teams_of(
    caller: CallerDep, directory: ProjectDirectoryDep, organization_id: str
) -> list[schemas.TeamRole]:
    """The caller's teams in the organization, each with their role there."""
    roles = caller.team_roles_in(organization_id)

    return [
        team_role(t.id, t.name, roles[t.id])
        for t in directory.teams_of(organization_id)
        if t.id in roles
    ]


@router.get("/me")
def me(
    caller: CallerDep,
    directory: ProjectDirectoryDep,
    x_organization: OrganizationHeader = None,
) -> schemas.Me:
    """Who is calling: the organization role, each team with its role, the organization-wide permissions (project permissions come with each project) and what the token limits."""
    org = requested_org(caller, x_organization, None)
    role = caller.role_in(org.id) if org else None
    project = (
        directory.project(org.id, caller.project_id)
        if org and caller.project_id
        else None
    )
    app = (
        directory.app(project.id, caller.app_id) if project and caller.app_id else None
    )

    return schemas.Me(
        user={
            "id": caller.user.id,
            "name": caller.user.name,
            "email": caller.user.email,
        },
        organization=org_dict(org) if org else None,
        organizations=[org_dict(o) for o, _ in caller.organizations]
        if caller.all_organizations
        else None,
        role=role,
        role_label=ROLE_LABELS.get(role, role) if role else None,
        scope=caller.scope,
        permissions=caller.permissions_in(org.id if org else None),
        token=caller.token_id,
        project=common.Named(id=project.id, name=project.name) if project else None,
        app=common.AppRef(id=app.id, name=app.name, registry_id=app.registry_id)
        if app
        else None,
        min_client_version=MIN_CLIENT_VERSION,
        teams=teams_of(caller, directory, org.id) if org else [],
    )


@router.get("/access")
def access(
    caller: CallerDep,
) -> schemas.AccessCatalog:
    return schemas.AccessCatalog(**catalog())


@router.get("/organizations")
def organizations(
    caller: CallerDep,
    directory: ProjectDirectoryDep,
) -> list[schemas.OrganizationRow]:
    return [
        schemas.OrganizationRow(
            id=o.id,
            name=o.name,
            slug=o.slug,
            role=role,
            role_label=ROLE_LABELS.get(role, role) if role else None,
            permissions=grants_of(role),
            grantable_scopes=grantable_scopes(
                role, *caller.team_roles_in(o.id).values()
            ),
            teams=teams_of(caller, directory, o.id),
        )
        for o, role in caller.organizations
    ]


@router.post("/tokens", status_code=201, include_in_schema=False)
def issue(
    body: schemas.IssueRequest,
    caller: CallerDep,
    auth: AuthDep,
    directory: ProjectDirectoryDep,
) -> schemas.Issued:
    minted = TokenMinter(auth, directory).mint(caller, body.scope, body.name)
    organization, project, app = minted.organization, minted.project, minted.app

    return schemas.Issued(
        token=minted.raw,
        id=minted.token.id,
        scope=minted.scope,
        expires_at=minted.token.expires_at,
        organization=org_dict(organization) if organization else None,
        organizations=None
        if organization
        else [org_dict(o) for o, _ in caller.organizations],
        project=common.Named(id=project.id, name=project.name) if project else None,
        app=common.AppRef(id=app.id, name=app.name, registry_id=app.registry_id)
        if app
        else None,
    )
