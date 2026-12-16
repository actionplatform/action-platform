"""The organization as its members see it: identity, access, members, teams, invitations, settings, template sources, audit events."""

import re
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from action_platform.core.access import ROLE_LABELS
from app.core.shared.ids import HYPHEN_RULE, hyphens_ok
from app.schemas.common import AppRef, Named, UtcDateTime


class TeamRole(BaseModel):
    id: str
    name: str
    role: str
    role_label: str

    @classmethod
    def of(cls, team_id: str, name: str, role: str) -> "TeamRole":
        return cls(
            id=team_id, name=name, role=role, role_label=ROLE_LABELS.get(role, role)
        )


class OrganizationRow(BaseModel):
    id: str
    name: str
    slug: str
    role: str | None = None
    role_label: str | None = None
    permissions: dict[str, bool]
    grantable_scopes: list[str]
    teams: list[TeamRole] = []


class Me(BaseModel):
    user: dict
    organization: dict | None = None
    organizations: list[dict] | None = None
    role: str | None = None
    role_label: str | None = None
    scope: list[str] | None = None
    permissions: dict[str, bool]
    token: str | None = None
    project: Named | None = None
    app: AppRef | None = None
    min_client_version: str | None = None
    teams: list[TeamRole] = []


class RoleInfo(BaseModel):
    id: str
    label: str
    description: str
    permissions: list[str]
    grantable_scopes: list[str]


class PermissionInfo(BaseModel):
    id: str
    domain: str
    title: str
    description: str
    risk: str


class DomainInfo(BaseModel):
    id: str
    label: str


class ScopeInfo(BaseModel):
    id: str
    label: str
    description: str
    permissions: list[str]


class AccessCatalog(BaseModel):
    roles: list[RoleInfo]
    team_roles: list[RoleInfo] = []
    domains: list[DomainInfo] = []
    permissions: list[PermissionInfo]
    scopes: list[ScopeInfo]
    default_scopes: list[str]


class IssueRequest(BaseModel):
    scope: str
    name: str | None = None


class Issued(BaseModel):
    token: str
    token_type: str = "Bearer"
    id: str
    scope: str
    expires_at: UtcDateTime
    organization: dict | None = None
    organizations: list[dict] | None = None
    project: Named | None = None
    app: AppRef | None = None


class TeamMemberRow(BaseModel):
    userId: str
    name: str
    email: str | None = None
    role: str
    role_label: str


class TeamRow(BaseModel):
    id: str
    name: str
    slug: str
    description: str | None = None
    oncall: str | None = None
    support_name: str | None = None
    support_url: str | None = None
    members: list[TeamMemberRow]
    projects: list[Named]


class MemberRow(BaseModel):
    user_id: str
    name: str
    email: str | None = None
    role: str
    role_label: str
    teams: list[TeamRole] = []


class CreateTeamRequest(BaseModel):
    name: str
    description: str | None = ""


class TeamMemberRequest(BaseModel):
    team_id: str
    user_id: str
    role: str = "developer"


class TeamMemberAdd(BaseModel):
    user_id: str
    role: str = "developer"


class TeamMemberRole(BaseModel):
    role: str


class TeamSeat(BaseModel):
    team_id: str
    role: str


class MemberUpdate(BaseModel):
    role: str


class MemberRoleRequest(BaseModel):
    user_id: str
    role: str


class TeamUpdate(BaseModel):
    name: str
    description: str | None = ""
    oncall: str | None = None
    support_name: str | None = None
    support_url: str | None = None

    def contacts(self) -> dict[str, str | None]:
        """The contact fields the request named, so one left out stays as it is."""
        sent = self.model_fields_set

        return {
            key: value
            for key, value in (
                ("oncall", self.oncall),
                ("support_name", self.support_name),
                ("support_url", self.support_url),
            )
            if key in sent
        }


class InvitationRow(BaseModel):
    id: str
    email: str | None = None
    login: str | None = None
    host_kind: str | None = None
    teams: list[str] = []
    team_roles: list[TeamRole] = []
    role: str | None = None
    status: str
    expires_at: UtcDateTime
    created_at: UtcDateTime
    inviter: str
    emailed_at: UtcDateTime | None = None
    email_error: str | None = None
    email_state: str = "off"


class InviteRequest(BaseModel):
    email: str
    role: str
    teams: list[TeamSeat] = []
    team_ids: list[str] = []


SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*[a-z0-9]$")


class OrganizationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    slug: str | None = Field(default=None, min_length=2, max_length=63)

    @field_validator("name")
    @classmethod
    def trimmed(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()

        if not value:
            raise ValueError("name is required")

        return value

    @field_validator("slug")
    @classmethod
    def lowercase_words(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()

        if not SLUG.match(value):
            raise ValueError(
                "slug may only hold lowercase letters, digits and hyphens, and must start and end with a letter or digit"
            )

        if not hyphens_ok(value):
            raise ValueError(f"slug {HYPHEN_RULE}")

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
    source_host_id: str | None = None
    created_at: UtcDateTime


class AddTemplateSource(BaseModel):
    name: str
    url: str
    ref: str | None = ""


class AuditEventRow(BaseModel):
    """`kind` names what happened (`invitation.created`, `member.removed`, `team.member_role_changed`…); `actor` is who did it (none for the platform), `subject` who or what it touched, `payload` the details: `role`, `team`, `before`, `after`, `approval`, an import's counts."""

    id: str
    kind: str
    actor_id: str | None = None
    actor: str | None = None
    subject: str
    payload: dict[str, Any] = {}
    at: UtcDateTime
