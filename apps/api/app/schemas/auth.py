from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import AppRef, Named, UtcDateTime
from app.schemas.organization import InvitationRow


class SignUpRequest(BaseModel):
    name: str
    email: str
    password: str
    invitation_id: str | None = None
    setup_token: str | None = None


class SignInRequest(BaseModel):
    email: str
    password: str
    ip_address: str | None = None
    user_agent: str | None = None


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    image: str | None = None
    must_change_password: bool = False


class SessionOut(BaseModel):
    id: str
    token: str
    cookie: str
    expires_at: UtcDateTime
    created_at: UtcDateTime
    updated_at: UtcDateTime
    ip_address: str | None = None
    user_agent: str | None = None
    active_organization_id: str | None = None


class OrganizationOut(BaseModel):
    id: str
    name: str
    slug: str


class Signed(BaseModel):
    user: UserOut
    session: SessionOut


class GoogleSigned(Signed):
    next: str


class IdentityOut(BaseModel):
    user: UserOut
    session: SessionOut
    organization: OrganizationOut | None = None
    organizations: list[OrganizationOut]
    role: str | None = None
    grants: dict[str, bool]


class BrowserSessionOut(BaseModel):
    id: str
    created_at: UtcDateTime
    updated_at: UtcDateTime
    expires_at: UtcDateTime
    ip_address: str | None = None
    user_agent: str | None = None
    current: bool


class ActiveOrganizationRequest(BaseModel):
    organization_id: str


class CreateOrganizationRequest(BaseModel):
    name: str
    slug: str
    git_author_name: str | None = None
    git_author_email: str | None = None


class AddMemberRequest(BaseModel):
    organization_id: str
    name: str
    email: str
    password: str
    role: str


class MemberAdded(BaseModel):
    user_id: str
    existed: bool
    invitation: InvitationRow | None = None


class DeviceCodeRequest(BaseModel):
    client_id: str | None = None
    scope: str | None = None


class DeviceCodeOut(BaseModel):
    device_code: str
    user_code: str
    verification_uri: str
    verification_uri_complete: str
    expires_in: int
    interval: int


class DeviceTokenRequest(BaseModel):
    grant_type: str
    device_code: str
    client_id: str | None = None


class DeviceTokenOut(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    scope: str
    expires_in: int


class GrantIn(BaseModel):
    scope: list[str] = Field(default_factory=list)
    organization_id: str | None = None
    project_id: str | None = None
    app_id: str | None = None


class GrantOut(GrantIn):
    pass


class DeviceRequestOut(BaseModel):
    status: str
    requested: list[str]
    grant: GrantOut
    client_id: str | None = None
    expires_at: UtcDateTime


class DeviceDecision(BaseModel):
    user_code: str
    grant: GrantIn | None = None


class DeviceDecisionOut(BaseModel):
    status: str


class IssueTokenRequest(BaseModel):
    name: str
    scope: str
    organization_id: str | None = None
    project_id: str | None = None
    app_id: str | None = None


class TokenIssued(BaseModel):
    id: str
    token: str
    token_type: str = "Bearer"
    scope: list[str]
    expires_at: UtcDateTime
    organization: dict | None = None
    organizations: list[dict] | None = None
    project: Named | None = None
    app: AppRef | None = None


class TokenClientOut(BaseModel):
    name: str
    first_seen_at: UtcDateTime
    last_seen_at: UtcDateTime


class TokenOut(BaseModel):
    id: str
    name: str
    scope: list[str]
    organization: Named | None = None
    project: Named | None = None
    app: Named | None = None
    created_at: UtcDateTime
    expires_at: UtcDateTime
    last_used_at: UtcDateTime | None = None
    clients: list[TokenClientOut]


class VerifyTokenRequest(BaseModel):
    token: str
    client: str | None = None


class TokenClaimsOut(BaseModel):
    id: str
    user: UserOut
    organization: OrganizationOut | None = None
    organizations: list[OrganizationOut]
    all_organizations: bool
    scope: list[str]
    project_id: str | None = None
    app_id: str | None = None
    role: str | None = None


class AuthStatus(BaseModel):
    configured: bool
    users: int
    organizations: int = 0
    password_recovery: bool = False
    google: bool = False
    setup: Literal["open", "closed"] = "closed"


class GoogleStartRequest(BaseModel):
    origin: str | None = None
    next: str = "/projects"


class GoogleStartOut(BaseModel):
    url: str
    verifier: str


class GoogleCallbackRequest(BaseModel):
    origin: str | None = None
    code: str
    state: str
    verifier: str
    ip_address: str | None = None
    user_agent: str | None = None


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    password: str


class VerifyLoginStart(BaseModel):
    origin: str | None = None


class VerifyLoginStarted(BaseModel):
    url: str


class VerifyLoginCallback(BaseModel):
    origin: str | None = None
    code: str
    state: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class OpenInvitation(BaseModel):
    id: str
    email: str | None = None
    login: str | None = None
    host_kind: str | None = None
    role: str
    status: str
    expired: bool
    inviter: str
    organization: OrganizationOut
