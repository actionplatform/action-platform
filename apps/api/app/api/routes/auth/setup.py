"""Organizations and their members, created by the web app on setup."""

from fastapi import APIRouter, Depends

from app.api.dependencies import (
    AuthDep,
    InvitationSenderDep,
    OrganizationDirectoryDep,
)
from app.api.routes.auth.support import (
    current_session,
    organization_out,
)
from app.schemas import auth as schemas
from app.schemas.refs import SessionRef

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/organizations", status_code=201)
def create_organization(
    body: schemas.CreateOrganizationRequest,
    auth: AuthDep,
    session: SessionRef = Depends(current_session),
) -> schemas.OrganizationOut:
    return organization_out(
        auth.create_organization(
            session, body.name, body.slug, body.git_author_name, body.git_author_email
        )
    )


@router.post("/members", status_code=201)
def add_member(
    body: schemas.AddMemberRequest,
    auth: AuthDep,
    directory: OrganizationDirectoryDep,
    sender: InvitationSenderDep,
    session: SessionRef = Depends(current_session),
) -> schemas.MemberAdded:
    """A new email gets an account at once; an account that already exists gets an invitation (emailed when SMTP is set up) and joins only by accepting it: `existed` and `invitation` say which."""
    user, invitation = auth.add_member_account(
        session, body.organization_id, body.name, body.email, body.password, body.role
    )

    if invitation is None:
        directory.joined(body.organization_id, user, session.user_id)

        return schemas.MemberAdded(user_id=user.id, existed=False)

    directory.invited(invitation, session.user_id)

    if invitation.emailed_at is None:
        sender.send(directory, invitation.id)

    return schemas.MemberAdded(
        user_id=user.id,
        existed=True,
        invitation=directory.invitation_row(
            invitation, invitation.inviter, sender.enabled
        ),
    )
