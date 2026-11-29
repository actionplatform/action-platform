"""Teams and members."""

from fastapi import APIRouter

from action_platform.core.access import ORG_ROLES, ROLE_LABELS
from app.api.dependencies import (
    CallerDep,
    LegacyOrganizationQuery,
    OrganizationHeader,
    OrganizationRepoDep,
    OrgDep,
    allowed,
    manageable,
    required_org,
    team_managed,
    team_role,
)
from app.core.errors import Forbidden, Invalid
from app.schemas import common, organization as schemas
from app.schemas.common import Page, paged

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.get("/teams")
def teams(
    caller: CallerDep,
    directory: OrganizationRepoDep,
    x_organization: OrganizationHeader = None,
    organization: LegacyOrganizationQuery = None,
    page: int | None = None,
    per: int = 10,
) -> list[schemas.TeamRow] | Page[schemas.TeamRow]:
    org = required_org(caller, x_organization, organization)

    return paged(
        [
            schemas.TeamRow(
                id=t.id,
                name=t.name,
                slug=t.slug,
                description=t.description,
                members=[
                    schemas.TeamMemberRow(
                        userId=u.id,
                        name=u.name,
                        email=u.email,
                        role=role,
                        role_label=ROLE_LABELS.get(role, role),
                    )
                    for u, role in directory.team_roster(t.id)
                ],
                projects=[
                    common.Named(id=p.id, name=p.name)
                    for p in directory.team_projects_of(t.id)
                    if caller.reaches(p)
                ],
            )
            for t in directory.teams_of(org.id)
        ],
        page,
        per,
    )


@router.get("/members")
def members(
    caller: CallerDep,
    directory: OrganizationRepoDep,
    x_organization: OrganizationHeader = None,
    organization: LegacyOrganizationQuery = None,
    page: int | None = None,
    per: int = 10,
) -> list[schemas.MemberRow] | Page[schemas.MemberRow]:
    org = required_org(caller, x_organization, organization)
    seats = directory.seats_of(org.id)

    return paged(
        [
            schemas.MemberRow(
                user_id=u.id,
                name=u.name,
                email=u.email,
                role=m.role,
                role_label=ROLE_LABELS.get(m.role, m.role),
                teams=[
                    team_role(t.id, t.name, role) for t, role in seats.get(u.id, [])
                ],
            )
            for m, u in directory.members_of(org.id)
        ],
        page,
        per,
    )


@router.post("/teams", status_code=201)
def create_team(
    body: schemas.CreateTeamRequest,
    caller: CallerDep,
    directory: OrganizationRepoDep,
    x_organization: OrganizationHeader = None,
) -> common.Created:
    org = required_org(caller, x_organization, None)
    manageable(caller, org, "teams")
    team = directory.create_team(org.id, body.name, body.description or "")

    return common.Created(id=team.id, name=team.name, slug=team.slug)


@router.post("/teams/{team_id}/members", status_code=201)
def add_member_to_team(
    team_id: str,
    body: schemas.TeamMemberAdd,
    caller: CallerDep,
    directory: OrganizationRepoDep,
    x_organization: OrganizationHeader = None,
) -> common.Ok:
    org = required_org(caller, x_organization, None)
    team_managed(caller, org, team_id)
    directory.add_team_member(org.id, team_id, body.user_id, body.role)

    return common.Ok()


@router.put("/teams/{team_id}/members/{user_id}")
def set_team_member_role(
    team_id: str,
    user_id: str,
    body: schemas.TeamMemberRole,
    org: OrgDep,
    caller: CallerDep,
    directory: OrganizationRepoDep,
) -> common.Ok:
    """The member's role in the team: viewer, developer, deployer or maintainer. Owners, admins and the team's maintainers change it."""
    team_managed(caller, org, team_id)
    directory.set_team_role(org.id, team_id, user_id, body.role)

    return common.Ok()


@router.post("/teams/members", status_code=201, include_in_schema=False)
def add_team_member(
    body: schemas.TeamMemberRequest,
    caller: CallerDep,
    directory: OrganizationRepoDep,
    x_organization: OrganizationHeader = None,
) -> common.Ok:
    return add_member_to_team(
        body.team_id,
        schemas.TeamMemberAdd(user_id=body.user_id, role=body.role),
        caller,
        directory,
        x_organization,
    )


@router.patch("/members/{user_id}")
def update_member(
    user_id: str,
    body: schemas.MemberUpdate,
    caller: CallerDep,
    directory: OrganizationRepoDep,
    x_organization: OrganizationHeader = None,
) -> common.Ok:
    org = required_org(caller, x_organization, None)
    manageable(caller, org, "members/role")

    if body.role not in ORG_ROLES:
        raise Invalid(
            "an organization role is owner, admin or member; "
            "a team role is set on the team: PUT /api/v1/teams/{team_id}/members/{user_id}"
        )

    current = directory.role_in(user_id, org.id)

    if (body.role == "owner" or current == "owner") and directory.role_in(
        caller.user.id, org.id
    ) != "owner":
        raise Forbidden("only an owner may give or take the owner role")

    directory.set_member_role(org.id, user_id, body.role)

    return common.Ok()


@router.post("/members/role", include_in_schema=False)
def set_member_role(
    body: schemas.MemberRoleRequest,
    caller: CallerDep,
    directory: OrganizationRepoDep,
    x_organization: OrganizationHeader = None,
) -> common.Ok:
    return update_member(
        body.user_id,
        schemas.MemberUpdate(role=body.role),
        caller,
        directory,
        x_organization,
    )


@router.put("/teams/{team_id}")
def update_team(
    team_id: str,
    body: schemas.TeamUpdate,
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationRepoDep,
) -> dict:
    allowed(caller, org, "org.manage")
    team = writes.update_team(org.id, team_id, body.name, body.description or "")

    return {"id": team.id, "name": team.name, "slug": team.slug}


@router.delete("/teams/{team_id}", status_code=204)
def delete_team(
    team_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationRepoDep,
) -> None:
    allowed(caller, org, "org.manage")
    writes.delete_team(org.id, team_id)


@router.delete("/teams/{team_id}/members/{user_id}", status_code=204)
def remove_team_member(
    team_id: str,
    user_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationRepoDep,
) -> None:
    team_managed(caller, org, team_id)
    writes.remove_team_member(org.id, team_id, user_id)


@router.delete("/members/{user_id}", status_code=204)
def remove_member(
    user_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationRepoDep,
) -> None:
    allowed(caller, org, "org.manage")

    if (
        writes.role_in(user_id, org.id) == "owner"
        and writes.role_in(caller.user.id, org.id) != "owner"
    ):
        raise Forbidden("only an owner may remove an owner")

    writes.remove_member(org.id, user_id)
