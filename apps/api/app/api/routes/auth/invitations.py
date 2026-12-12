"""Opening and accepting an invitation."""

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.dependencies import (
    AuthDep,
    HostProvidersDep,
    OrganizationDirectoryDep,
    public_origin,
)
from app.api.routes.auth.support import (
    current_session,
    limited,
    organization_out,
)
from app.schemas import auth as schemas
from app.schemas.refs import SessionRef
from app.services.auth.service import (
    now,
)
from app.services.organization.invitations import InvitationProof

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/invitations/{id}", dependencies=[Depends(limited("invitation-open"))])
def open_invitation(
    id: str,
    directory: OrganizationDirectoryDep,
) -> schemas.OpenInvitation:
    found = directory.invitation(id)

    if found is None:
        raise HTTPException(404, "invitation not found")

    invitation, inviter, organization = found

    return schemas.OpenInvitation(
        id=invitation.id,
        email=invitation.email,
        login=invitation.host_login,
        host_kind=invitation.host_kind,
        role=invitation.role or "developer",
        status=invitation.status,
        expired=invitation.expires_at < now(),
        inviter=inviter.name,
        organization=organization_out(organization),
    )


@router.post(
    "/invitations/{id}/accept", dependencies=[Depends(limited("invitation-accept"))]
)
def accept_invitation(
    id: str,
    auth: AuthDep,
    directory: OrganizationDirectoryDep,
    session: SessionRef = Depends(current_session),
) -> schemas.OrganizationOut:
    identity = auth.identity_of(session)
    organization = directory.accept(id, identity.user)
    auth.set_active_organization(session, organization.id)

    return organization_out(organization)


def proof(request: Request, auth: AuthDep, providers: HostProvidersDep):
    return InvitationProof(
        auth.db, request.app.state.sealer, request.app.state.secrets, providers
    )


@router.post(
    "/invitations/{id}/verify", dependencies=[Depends(limited("invitation-verify"))]
)
def verify_login(
    id: str,
    body: schemas.VerifyLoginStart,
    request: Request,
    auth: AuthDep,
    session: SessionRef = Depends(current_session),
    proofs: InvitationProof = Depends(proof),
) -> schemas.VerifyLoginStarted:
    identity = auth.identity_of(session)

    return schemas.VerifyLoginStarted(
        url=proofs.start(id, identity.user, public_origin(request, body.origin))
    )


@router.post(
    "/invitations/{id}/verify/callback",
    dependencies=[Depends(limited("invitation-verify"))],
)
def verify_login_callback(
    id: str,
    body: schemas.VerifyLoginCallback,
    request: Request,
    auth: AuthDep,
    session: SessionRef = Depends(current_session),
    proofs: InvitationProof = Depends(proof),
) -> schemas.OrganizationOut:
    identity = auth.identity_of(session)
    organization = proofs.finish(
        id, identity.user, public_origin(request, body.origin), body.code, body.state
    )
    auth.set_active_organization(session, organization.id)

    return organization_out(organization)
