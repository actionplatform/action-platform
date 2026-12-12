"""What every auth route shares: rate limits, the current session, and how rows are shaped for the web app."""

import ipaddress
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import Depends, Header, HTTPException, Request

from action_platform.core.access import Grant, grants_of, parse_scopes
from action_platform.runtime.settings import settings
from app.api.dependencies import get_auth
from app.api.ratelimit import Lockout, RateLimiter
from app.core.auth.cookies import SessionCookie
from app.core.auth.jwt import looks_like_jwt
from app.core.db import DbSession
from app.core.db.database import after_commit
from app.schemas import auth as schemas, common
from app.schemas.refs import ApiTokenRef, DeviceCodeRef, OrganizationRef, SessionRef
from app.services.auth.errors import AuthError, Unauthenticated
from app.services.auth.service import (
    AuthService,
    Identity,
)

LIMITS = {
    "sign-in": RateLimiter("auth:sign-in", 10, 60),
    "sign-up": RateLimiter("auth:sign-up", 10, 60),
    "password-forgot": RateLimiter("auth:password-forgot", 5, 60),
    "password-reset": RateLimiter("auth:password-reset", 10, 60),
    "password-change": RateLimiter("auth:password-change", 5, 60),
    "google": RateLimiter("auth:google", 20, 60),
    "device-code": RateLimiter("auth:device-code", 20, 60),
    "device-token": RateLimiter("auth:device-token", 40, 60),
    "invitation-open": RateLimiter("auth:invitation-open", 30, 60),
    "invitation-accept": RateLimiter("auth:invitation-accept", 10, 60),
    "invitation-verify": RateLimiter("auth:invitation-verify", 10, 60),
    "invitation-send": RateLimiter("auth:invitation-send", 20, 60),
}

LOCKOUT_MINUTES = 15
ACCOUNT_LOCKOUT = Lockout(
    "auth:account-lockout", 5, LOCKOUT_MINUTES * 60, LOCKOUT_MINUTES * 60
)
WRONG_PASSWORD = {"invalid_credentials", "wrong_password"}


def _trusted(peer: str) -> bool:
    try:
        address = ipaddress.ip_address(peer)
    except ValueError:
        return False

    for cidr in settings.api.trusted_proxies.split(","):
        cidr = cidr.strip()

        if not cidr:
            continue

        try:
            if address in ipaddress.ip_network(cidr, strict=False):
                return True
        except ValueError:
            continue

    return False


def client_ip(request: Request) -> str:
    """The peer's address — or, when the peer is one of the trusted proxies, the address that proxy appended to X-Forwarded-For; what the client itself put in the header never counts."""
    peer = request.client.host if request.client else "unknown"
    forwarded = request.headers.get("x-forwarded-for", "")

    if forwarded and _trusted(peer):
        return forwarded.rsplit(",", 1)[-1].strip() or peer

    return peer


def limited(name: str):
    def check(request: Request) -> None:
        if not LIMITS[name].allow(client_ip(request)):
            raise HTTPException(429, "too many attempts, wait a minute")

    return check


@contextmanager
def password_attempt(email: str, db: DbSession) -> Iterator[None]:
    """Refuse while the account is locked out; a wrong password counts towards the lockout, a right one clears the count once the request commits."""
    key = email.strip().lower()

    if ACCOUNT_LOCKOUT.locked(key):
        raise AuthError(
            "account_locked",
            f"too many wrong passwords for this account, try again in {LOCKOUT_MINUTES} minutes",
            429,
        )

    try:
        yield
    except AuthError as e:
        if e.code in WRONG_PASSWORD:
            ACCOUNT_LOCKOUT.fail(key)

        raise

    after_commit(db, lambda: ACCOUNT_LOCKOUT.succeed(key))


def signed_in_session(
    request: Request,
    auth: AuthService = Depends(get_auth),
    x_session_token: str | None = Header(default=None),
    x_session_cookie: str | None = Header(default=None),
) -> SessionRef:
    authorization = request.headers.get("authorization", "")
    bearer = (
        authorization[7:].strip() if authorization.lower().startswith("bearer ") else ""
    )
    session = None

    if bearer and not looks_like_jwt(bearer):
        session = auth.session_from_token(bearer)

    if session is None and x_session_token:
        session = auth.session_from_token(x_session_token)

    if session is None and x_session_cookie:
        session = auth.session_from_cookie(x_session_cookie)

    if session is None and request.headers.get("cookie"):
        session = auth.session_from_cookie(
            SessionCookie.value(request.headers["cookie"])
        )

    if session is None:
        raise Unauthenticated()

    return session


def current_session(
    auth: AuthService = Depends(get_auth),
    session: SessionRef = Depends(signed_in_session),
) -> SessionRef:
    """The signed-in session, refused while its user still has to replace a password someone else chose."""
    return auth.settled(session)


def user_out(user) -> schemas.UserOut:
    return schemas.UserOut(
        id=user.id,
        name=user.name,
        email=user.email,
        image=user.image,
        must_change_password=user.must_change_password,
    )


def session_out(auth: AuthService, session: SessionRef) -> schemas.SessionOut:
    return schemas.SessionOut(
        id=session.id,
        token=session.token,
        cookie=auth.cookie_for(session),
        expires_at=session.expires_at,
        created_at=session.created_at,
        updated_at=session.updated_at,
        ip_address=session.ip_address,
        user_agent=session.user_agent,
        active_organization_id=session.active_organization_id,
    )


def organization_out(organization: OrganizationRef) -> schemas.OrganizationOut:
    return schemas.OrganizationOut(
        id=organization.id, name=organization.name, slug=organization.slug
    )


def identity_out(auth: AuthService, identity: Identity) -> schemas.IdentityOut:
    return schemas.IdentityOut(
        user=user_out(identity.user),
        session=session_out(auth, identity.session),
        organization=organization_out(identity.organization)
        if identity.organization
        else None,
        organizations=[
            organization_out(o) for o in auth.organizations_of(identity.user.id)
        ],
        role=identity.role,
        grants=grants_of(identity.role),
    )


def signed(auth: AuthService, user, session: SessionRef) -> schemas.Signed:
    return schemas.Signed(user=user_out(user), session=session_out(auth, session))


def grant_of(body: schemas.GrantIn | None) -> Grant:
    if body is None:
        return Grant()

    return Grant(
        parse_scopes(" ".join(body.scope)),
        body.organization_id or None,
        body.project_id or None,
        body.app_id or None,
    )


def grant_out(grant: Grant) -> schemas.GrantOut:
    return schemas.GrantOut(
        scope=grant.scope,
        organization_id=grant.organization_id,
        project_id=grant.project_id,
        app_id=grant.app_id,
    )


def device_request_out(
    auth: AuthService, code: DeviceCodeRef
) -> schemas.DeviceRequestOut:
    grant = Grant.parse(code.scope)

    return schemas.DeviceRequestOut(
        status=auth.device_status(code),
        requested=grant.scope,
        grant=grant_out(grant),
        client_id=code.client_id,
        expires_at=code.expires_at,
    )


def token_out(auth: AuthService, token: ApiTokenRef, clients) -> schemas.TokenOut:
    def named(kind: str, id: str | None, fallback: str) -> common.Named | None:
        if not id:
            return None

        return common.Named(id=id, name=auth.target_name(kind, id) or fallback)

    return schemas.TokenOut(
        id=token.id,
        name=token.name,
        scope=parse_scopes(token.scope),
        organization=named(
            "organization", token.organization_id, "deleted organization"
        ),
        project=named("project", token.project_id, "deleted project"),
        app=named("app", token.app_id, "deleted app"),
        created_at=token.created_at,
        expires_at=token.expires_at,
        last_used_at=token.last_used_at,
        clients=[
            schemas.TokenClientOut(
                name=c.name, first_seen_at=c.first_seen_at, last_seen_at=c.last_seen_at
            )
            for c in clients
        ],
    )
