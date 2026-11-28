"""The organization as its members see it: identity, access, members, teams, invitations, settings, template sources."""

import re
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import AppRef, Named, UtcDateTime


class OrganizationRow(BaseModel):
    id: str
    name: str
    slug: str
    role: Optional[str] = None
    role_label: Optional[str] = None
    permissions: dict[str, bool]
    grantable_scopes: list[str]


class Me(BaseModel):
    user: dict
    organization: Optional[dict] = None
    organizations: Optional[list[dict]] = None
    role: Optional[str] = None
    role_label: Optional[str] = None
    scope: Optional[list[str]] = None
    permissions: dict[str, bool]
    token: Optional[str] = None
    project: Optional[Named] = None
    app: Optional[AppRef] = None


class RoleInfo(BaseModel):
    id: str
    label: str
    description: str
    permissions: list[str]
    grantable_scopes: list[str]


class PermissionInfo(BaseModel):
    id: str
    description: str


class ScopeInfo(BaseModel):
    id: str
    label: str
    description: str
    permissions: list[str]


class AccessCatalog(BaseModel):
    roles: list[RoleInfo]
    permissions: list[PermissionInfo]
    scopes: list[ScopeInfo]
    default_scopes: list[str]


class IssueRequest(BaseModel):
    scope: str
    name: Optional[str] = None


class Issued(BaseModel):
    token: str
    token_type: str = "Bearer"
    id: str
    scope: str
    expires_at: UtcDateTime
    organization: Optional[dict] = None
    organizations: Optional[list[dict]] = None
    project: Optional[Named] = None
    app: Optional[AppRef] = None


class TeamMemberRow(BaseModel):
    userId: str
    name: str
    email: str


class TeamRow(BaseModel):
    id: str
    name: str
    slug: str
    description: Optional[str] = None
    members: list[TeamMemberRow]
    projects: list[Named]


class MemberRow(BaseModel):
    user_id: str
    name: str
    email: str
    role: str
    role_label: str


class CreateTeamRequest(BaseModel):
    name: str
    description: Optional[str] = ""


class TeamMemberRequest(BaseModel):
    team_id: str
    user_id: str


class TeamMemberAdd(BaseModel):
    user_id: str


class MemberUpdate(BaseModel):
    role: str


class MemberRoleRequest(BaseModel):
    user_id: str
    role: str


class TeamUpdate(BaseModel):
    name: str
    description: Optional[str] = ""


class InvitationRow(BaseModel):
    id: str
    email: Optional[str] = None
    login: Optional[str] = None
    host_kind: Optional[str] = None
    teams: list[str] = []
    role: Optional[str] = None
    status: str
    expires_at: UtcDateTime
    created_at: UtcDateTime
    inviter: str
    emailed_at: Optional[UtcDateTime] = None
    email_error: Optional[str] = None
    email_state: str = "off"


class InviteRequest(BaseModel):
    email: str
    role: str
    team_ids: list[str] = []


SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*[a-z0-9]$")


class OrganizationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    slug: Optional[str] = Field(default=None, min_length=2, max_length=63)

    @field_validator("name")
    @classmethod
    def trimmed(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None

        value = value.strip()

        if not value:
            raise ValueError("name is required")

        return value

    @field_validator("slug")
    @classmethod
    def lowercase_words(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None

        value = value.strip()

        if not SLUG.match(value):
            raise ValueError(
                "slug may only hold lowercase letters, digits and hyphens, and must start and end with a letter or digit"
            )

        return value

    @model_validator(mode="after")
    def something_to_change(self) -> "OrganizationUpdate":
        if self.name is None and self.slug is None:
            raise ValueError("send a name, a slug, or both")

        return self


class OrganizationInfo(BaseModel):
    id: str
    name: str
    slug: str


class GitAuthor(BaseModel):
    name: str
    email: str


class TemplateSourceRow(BaseModel):
    id: str
    name: str
    url: str
    ref: str
    source_host_id: Optional[str] = None
    created_at: UtcDateTime


class AddTemplateSource(BaseModel):
    name: str
    url: str
    ref: Optional[str] = ""
