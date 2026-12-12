"""Invitations into the organization."""

from fastapi import APIRouter, Depends

from app.api.dependencies import (
    CallerDep,
    InvitationSenderDep,
    OrganizationDirectoryDep,
    OrgDep,
    allowed,
)
from app.api.routes.auth.support import limited
from app.core.errors import Conflict, Forbidden, NotFound
from app.schemas import organization as schemas
from app.schemas.common import Page, paged

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.get("/invitations")
def invitations(
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationDirectoryDep,
    sender: InvitationSenderDep,
    page: int | None = None,
    per: int = 10,
) -> list[schemas.InvitationRow] | Page[schemas.InvitationRow]:
    allowed(caller, org, "org.manage")

    return paged(
        [
            writes.invitation_row(i, u, sender.enabled)
            for i, u in writes.invitations_of(org.id)
        ],
        page,
        per,
    )


@router.post(
    "/invitations",
    status_code=201,
    dependencies=[Depends(limited("invitation-send"))],
)
def invite(
    body: schemas.InviteRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationDirectoryDep,
    sender: InvitationSenderDep,
) -> schemas.InvitationRow:
    allowed(caller, org, "org.manage")

    if body.role == "owner" and writes.role_in(caller.user.id, org.id) != "owner":
        raise Forbidden("only an owner may give or take the owner role")

    role, teams = writes.invitation_seats(org.id, body.role, body.team_ids, body.teams)
    i = writes.invite(org.id, caller.user.id, body.email, role, teams)

    if i.emailed_at is None:
        sender.send(writes, i.id)

    return writes.invitation_row(i, caller.user, sender.enabled)


@router.post(
    "/invitations/{id}/resend", dependencies=[Depends(limited("invitation-send"))]
)
def resend_invitation(
    id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationDirectoryDep,
    sender: InvitationSenderDep,
) -> schemas.InvitationRow:
    """Send the invitation email again: same id, expiry renewed. A failed send is recorded on the invitation, not raised."""
    allowed(caller, org, "org.manage")

    if not sender.enabled:
        raise Conflict("email is not configured: set AP_SMTP_HOST")

    found = next(((i, u) for i, u in writes.invitations_of(org.id) if i.id == id), None)

    if found is None:
        raise NotFound("invitation not found")

    if not found[0].email:
        raise Conflict("this invitation is for a login, not an email: nothing to send")

    if found[0].role == "owner" and writes.role_in(caller.user.id, org.id) != "owner":
        raise Forbidden("only an owner may give or take the owner role")

    i = writes.renew_invitation(org.id, id, caller.user.id)
    sender.send(writes, id)

    return writes.invitation_row(i, caller.user, sender.enabled)


@router.delete("/invitations/{id}", status_code=204)
def cancel_invitation(
    id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationDirectoryDep,
) -> None:
    allowed(caller, org, "org.manage")
    writes.cancel_invitation(org.id, id, caller.user.id)
