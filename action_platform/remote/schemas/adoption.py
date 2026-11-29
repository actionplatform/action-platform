"""Code hosts and the organizations, repositories, teams and people brought in from them."""

from __future__ import annotations

from pydantic import Field

from action_platform.remote.schemas.base import Open, UtcDateTime


class HostRow(Open):
    id: str
    kind: str
    name: str
    base_url: str | None = None
    username: str | None = None
    default_owner: str | None = None
    auth_kind: str
    login: str | None = None
    created_at: UtcDateTime


class AppHost(Open):
    source_host_id: str | None = None


class ImportOrganization(Open):
    login: str
    name: str
    kind: str
    avatar: str | None = None


class ImportOrganizations(Open):
    organizations: list[ImportOrganization]
    install_url: str | None = None


class ImportRepository(Open):
    full_name: str
    name: str
    description: str | None = None
    private: bool
    archived: bool
    fork: bool
    language: str | None = None
    default_branch: str
    url: str
    pushed_at: str | None = None
    imported_as: str | None = None


class ImportProject(Open):
    number: int | str
    title: str
    description: str | None = None
    closed: bool
    url: str | None = None
    repositories: list[str]
    exists: bool


class ImportTeam(Open):
    slug: str
    name: str
    description: str | None = None
    members: list[str]
    repositories: list[str]
    exists: bool


class ImportPerson(Open):
    login: str
    name: str
    email: str | None = None
    avatar: str | None = None
    role: str = "member"
    status: str


class ImportPreview(Open):
    organization: str
    host_kind: str = "github"
    repositories: list[ImportRepository]
    projects: list[ImportProject] = Field(default_factory=list)
    teams: list[ImportTeam]
    people: list[ImportPerson]
    problems: list[str] = Field(default_factory=list)
    limits: list[str] = Field(default_factory=list)


class ProjectInstallPlanApp(Open):
    app_id: str
    name: str
    state: str
    reason: str | None = None
    skipped: bool = False
    settings: dict[str, str] | None = None
    plan: dict | None = None


class ProjectInstallPlan(Open):
    job: str
    finished_at: UtcDateTime | None = None
    branch: str | None = None
    apps: list[ProjectInstallPlanApp]
