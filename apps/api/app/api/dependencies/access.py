"""Who is calling and which organization the request is about."""

from fastapi import HTTPException, Request, Response

from action_platform.core.access import can
from app.schemas.refs import OrganizationRef, ProjectRef
from app.services.access.caller import Caller
from app.services.configuration import ConfigGuard

MANAGE = {
    "teams": "org.manage",
    "members/role": "org.manage",
}


def get_caller(request: Request) -> Caller:
    caller = getattr(request.state, "caller", None)

    if caller is None:
        raise HTTPException(401, "unauthorized")

    return caller


def requested_org(
    caller: Caller, x_organization: str | None, organization: str | None
) -> OrganizationRef | None:
    wanted = (x_organization or organization or "").strip()

    if wanted and (caller.all_organizations or caller.scope is None):
        found = caller.member_of(wanted)

        if found is not None:
            return found

    return caller.organization


def required_org(
    caller: Caller, x_organization: str | None, organization: str | None
) -> OrganizationRef:
    org = requested_org(caller, x_organization, organization)

    if org is None:
        raise HTTPException(
            400,
            "this token spans every organization: send X-Organization: <id or slug>",
        )

    return org


def org_of(caller: Caller, x_organization: str | None) -> OrganizationRef:
    return required_org(caller, x_organization, None)


def allowed(caller: Caller, org: OrganizationRef, permission: str) -> None:
    caller.require_org(org.id, permission)


def permitted(caller: Caller, project: ProjectRef, permission: str) -> None:
    """A permission on a project the caller already reaches: their role on it ∩ the token's scope."""
    ok, why = caller.may(project, permission)

    if not ok:
        raise HTTPException(403, why)


def guarded(caller: Caller, project: ProjectRef, scopes: list[str]) -> None:
    """A change that reaches scopes of criticality medium or above (`scopes`) needs app.release."""
    if not scopes:
        return

    ok, why = caller.may(project, "app.release")

    if not ok:
        raise HTTPException(
            403, f"this changes what {', '.join(scopes)} run (medium or above): {why}"
        )


def team_managed(caller: Caller, org: OrganizationRef, team_id: str) -> None:
    """Changing who is in a team and with what role: an owner or admin, or a maintainer of that team; the token needs the admin scope and must not be limited to one project or app."""
    if caller.is_admin(org.id):
        allowed(caller, org, "team.manage")

        return

    if not can(caller.teams.get(team_id), "team.manage"):
        raise HTTPException(
            403, "only a maintainer of the team, an owner or an admin can change it"
        )

    ok, why = caller.allows(None, "team.manage")

    if not ok:
        raise HTTPException(403, why)

    if caller.project_id or caller.app_id:
        raise HTTPException(
            403, "a token limited to a project or app cannot manage the organization"
        )


def manageable(caller: Caller, org: OrganizationRef, path: str) -> None:
    permission = MANAGE[path]
    ok, why = caller.allows(org.id, permission)

    if not ok:
        raise HTTPException(403, why)

    if caller.project_id or caller.app_id:
        raise HTTPException(
            403, "a token limited to a project or app cannot manage the organization"
        )


def legacy_surface(request: Request, response: Response) -> None:
    if not getattr(request.state, "nested", False):
        response.headers["Deprecation"] = "true"


def config_guard(request: Request) -> ConfigGuard | None:
    """The check the gate attached for a route that rewrites the configuration from the clone; None when the app has no scope of criticality medium or above."""
    return getattr(request.state, "config_guard", None)
