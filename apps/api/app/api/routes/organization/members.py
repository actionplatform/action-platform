"""Teams and members."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from action_platform.core.access import ORG_ROLES, ROLE_LABELS, TEAM_ROLES
from app.api.dependencies import (
    CallerDep,
    LegacyOrganizationQuery,
    OrganizationDirectoryDep,
    OrganizationHeader,
    OrgDep,
    allowed,
    manageable,
    required_org,
    team_managed,
    team_role,
)
from app.core.errors import Forbidden, Invalid, NotFound
from app.modules.governance.api import HELD, HeldChangesDep, requester, waiting
from app.schemas import common, organization as schemas
from app.schemas.common import Page, answered, paged
from app.services.organization.emails import EmailReach
from app.services.organization.teams import TeamView

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.get("/teams")
def teams(
    caller: CallerDep,
    directory: OrganizationDirectoryDep,
    x_organization: OrganizationHeader = None,
    organization: LegacyOrganizationQuery = None,
    page: int | None = None,
    per: int = 10,
) -> list[schemas.TeamRow] | Page[schemas.TeamRow]:
    org = required_org(caller, x_organization, organization)

    return answered(TeamView(directory).rows(caller, org, page, per), page)


@router.get("/members")
def members(
    caller: CallerDep,
    directory: OrganizationDirectoryDep,
    x_organization: OrganizationHeader = None,
    organization: LegacyOrganizationQuery = None,
    page: int | None = None,
    per: int = 10,
) -> list[schemas.MemberRow] | Page[schemas.MemberRow]:
    org = required_org(caller, x_organization, organization)
    seats = directory.seats_of(org.id)
    reach = EmailReach.of(caller, org, seats)

    return paged(
        [
            schemas.MemberRow(
                user_id=u.id,
                name=u.name,
                email=reach.email(u),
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
    directory: OrganizationDirectoryDep,
    x_organization: OrganizationHeader = None,
) -> common.Created:
    org = required_org(caller, x_organization, None)
    manageable(caller, org, "teams")
    team = directory.create_team(org.id, body.name, body.description or "")

    return common.Created(id=team.id, name=team.name, slug=team.slug)


@router.post(
    "/teams/{team_id}/members",
    status_code=201,
    responses=HELD,
    response_model=common.Ok,
)
def add_member_to_team(
    team_id: str,
    body: schemas.TeamMemberAdd,
    caller: CallerDep,
    directory: OrganizationDirectoryDep,
    held: HeldChangesDep,
    x_organization: OrganizationHeader = None,
) -> common.Ok | JSONResponse:
    """Put a member in the team with a role. When the organization's policy holds team membership changes, nothing changes yet: 202 with `approval` and `message`, and it happens once approved."""
    org = required_org(caller, x_organization, None)
    team_managed(caller, org, team_id)

    if body.role not in TEAM_ROLES:
        raise Invalid(f"team role must be one of {', '.join(TEAM_ROLES)}")

    if directory.role_in(body.user_id, org.id) is None:
        raise Invalid("not a member of the organization")

    row = held.team_member(org.id, team_id, body.user_id, body.role, requester(caller))

    if row is not None:
        return waiting(row.id)

    directory.seat_in_team(org.id, team_id, body.user_id, body.role, caller.user.id)

    return common.Ok()


@router.put(
    "/teams/{team_id}/members/{user_id}", responses=HELD, response_model=common.Ok
)
def set_team_member_role(
    team_id: str,
    user_id: str,
    body: schemas.TeamMemberRole,
    org: OrgDep,
    caller: CallerDep,
    directory: OrganizationDirectoryDep,
    held: HeldChangesDep,
) -> common.Ok | JSONResponse:
    """The member's role in the team: viewer, developer, deployer or maintainer. Owners, admins and the team's maintainers change it. Held for an approval (202) when the organization's policy holds team membership changes."""
    team_managed(caller, org, team_id)

    if body.role not in TEAM_ROLES:
        raise Invalid(f"team role must be one of {', '.join(TEAM_ROLES)}")

    row = held.team_member(
        org.id, team_id, user_id, body.role, requester(caller), seated=True
    )

    if row is not None:
        return waiting(row.id)

    directory.change_team_role(org.id, team_id, user_id, body.role, caller.user.id)

    return common.Ok()


@router.post(
    "/teams/members",
    status_code=201,
    include_in_schema=False,
    responses=HELD,
    response_model=common.Ok,
)
def add_team_member(
    body: schemas.TeamMemberRequest,
    caller: CallerDep,
    directory: OrganizationDirectoryDep,
    held: HeldChangesDep,
    x_organization: OrganizationHeader = None,
) -> common.Ok | JSONResponse:
    return add_member_to_team(
        body.team_id,
        schemas.TeamMemberAdd(user_id=body.user_id, role=body.role),
        caller,
        directory,
        held,
        x_organization,
    )


@router.patch("/members/{user_id}")
def update_member(
    user_id: str,
    body: schemas.MemberUpdate,
    caller: CallerDep,
    directory: OrganizationDirectoryDep,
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

    directory.change_member_role(org.id, user_id, body.role, caller.user.id)

    return common.Ok()


@router.post("/members/role", include_in_schema=False)
def set_member_role(
    body: schemas.MemberRoleRequest,
    caller: CallerDep,
    directory: OrganizationDirectoryDep,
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
    writes: OrganizationDirectoryDep,
) -> dict:
    allowed(caller, org, "org.manage")
    team = writes.change_team(
        org.id,
        team_id,
        body.name,
        body.description or "",
        caller.user.id,
        body.contacts(),
    )

    return {"id": team.id, "name": team.name, "slug": team.slug}


@router.delete("/teams/{team_id}", status_code=204)
def delete_team(
    team_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationDirectoryDep,
) -> None:
    allowed(caller, org, "org.manage")
    writes.drop_team(org.id, team_id, caller.user.id)


@router.delete(
    "/teams/{team_id}/members/{user_id}",
    status_code=204,
    responses=HELD,
    response_model=None,
)
def remove_team_member(
    team_id: str,
    user_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationDirectoryDep,
    held: HeldChangesDep,
) -> JSONResponse | None:
    """Take a member out of the team; held for an approval (202) when the organization's policy holds team membership changes."""
    team_managed(caller, org, team_id)
    row = held.team_member(org.id, team_id, user_id, None, requester(caller))

    if row is not None:
        return waiting(row.id)

    writes.unseat_from_team(org.id, team_id, user_id, caller.user.id)

    return None


@router.delete("/members/{user_id}", status_code=204)
def remove_member(
    user_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationDirectoryDep,
) -> None:
    allowed(caller, org, "org.manage")

    if (
        writes.role_in(user_id, org.id) == "owner"
        and writes.role_in(caller.user.id, org.id) != "owner"
    ):
        raise Forbidden("only an owner may remove an owner")

    writes.remove(org.id, user_id, caller.user.id)


@router.post("/organization/leave", status_code=204)
def leave_organization(
    caller: CallerDep,
    writes: OrganizationDirectoryDep,
    x_organization: OrganizationHeader = None,
) -> None:
    """Leave the organization the call acts in (`X-Organization` names it): the caller loses its membership and every team seat in it, and their tokens stop reaching it. The last owner cannot leave (409); a read-only token or one limited to a project or app cannot either (403)."""
    org = required_org(caller, x_organization, None)
    named = caller.member_of(x_organization) if x_organization else org

    if named is None or named.id != org.id:
        raise NotFound("organization not found")

    ok, why = caller.may_leave()

    if not ok:
        raise Forbidden(why)

    writes.leave(org.id, caller.user.id)
