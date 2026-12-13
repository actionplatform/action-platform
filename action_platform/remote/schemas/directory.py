"""The organization: who is calling, organizations, projects, teams, members, invitations, plugin options."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from action_platform.remote.schemas.base import Named, Open, UtcDateTime


class TeamRole(Open):
    id: str
    name: str
    role: str
    role_label: str | None = None


class TeamSeat(BaseModel):
    team_id: str = Field(description="Team id from list_teams")
    role: Literal["maintainer", "deployer", "developer", "viewer"] = Field(
        description="The role in that team"
    )


class WhoAmI(BaseModel):
    server: str
    user: dict[str, Any] | None = None
    organization: dict[str, Any] | None = None
    organizations: list[dict[str, Any]] | None = None
    spans_every_organization: bool
    role: str | None = None
    teams: list[TeamRole] = Field(default_factory=list)
    scope: list[str] | None = None
    limited_to: dict[str, dict[str, Any] | None]
    can: dict[str, bool]
    client_version: str | None = None
    min_client_version: str | None = None
    upgrade: str | None = None


class OrganizationRow(Open):
    id: str
    name: str
    slug: str
    role: str | None = None
    role_label: str | None = None
    permissions: dict[str, bool] = Field(default_factory=dict)
    grantable_scopes: list[str] = Field(default_factory=list)
    teams: list[TeamRole] = Field(default_factory=list)


class AppRef(Open):
    id: str
    name: str
    registry_id: str
    ci: str | None = None
    archived_at: UtcDateTime | None = None


ArchivedFilter = Literal["exclude", "include", "only"]


class ProjectRow(Open):
    id: str
    name: str
    slug: str
    description: str | None = None
    archived_at: UtcDateTime | None = None
    team: Named | None = None
    apps: list[AppRef] = Field(default_factory=list)
    organization: Named | None = None


class TeamRow(Open):
    id: str
    name: str
    slug: str
    description: str | None = None
    members: list[dict[str, Any]] = Field(default_factory=list)
    projects: list[Named] = Field(default_factory=list)


class MemberRow(Open):
    user_id: str
    name: str
    email: str | None = None
    role: str
    role_label: str | None = None
    teams: list[TeamRole] = Field(default_factory=list)


class InvitationRow(Open):
    id: str
    email: str | None = None
    login: str | None = None
    host_kind: str | None = None
    teams: list[str] = Field(default_factory=list)
    team_roles: list[TeamRole] = Field(default_factory=list)
    role: str | None = None
    status: str
    expires_at: UtcDateTime
    created_at: UtcDateTime
    inviter: str


class Invitation(InvitationRow):
    link: str


class PluginOptions(Open):
    options: dict[str, Any] = Field(default_factory=dict)
    secrets: list[str] = Field(default_factory=list)


class Me(Open):
    """Who a token acts as: `/api/v1/me`, before whoami shapes it for an agent."""

    user: dict[str, Any] = Field(default_factory=dict)
    organization: dict[str, Any] | None = None
    organizations: list[dict[str, Any]] | None = None
    role: str | None = None
    role_label: str | None = None
    scope: list[str] | None = None
    permissions: dict[str, bool] = Field(default_factory=dict)
    project: dict[str, Any] | None = None
    app: dict[str, Any] | None = None
    min_client_version: str | None = None
    teams: list[TeamRole] = Field(default_factory=list)

    @property
    def role_name(self) -> str | None:
        """The role as people read it: its label when the platform sends one."""
        return self.role_label or self.role
