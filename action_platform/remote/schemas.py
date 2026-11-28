"""What the hosted API answers with, as pydantic models — the MCP tools' output schemas and the remote client's types. Names match the API's OpenAPI components; a contract test in apps/api keeps them level."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


def _utc(value: datetime) -> datetime:
    """Naive timestamps from older servers are UTC."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


UtcDateTime = Annotated[datetime, AfterValidator(_utc)]


class Open(BaseModel):
    """A row the platform shapes: the fields named here are guaranteed, the rest travel as they come."""

    model_config = ConfigDict(extra="allow")


class MatrixProject(BaseModel):
    type: str
    stack: str | None = None
    template: str
    default: bool = False
    description: str = ""


class MatrixCloud(BaseModel):
    name: str
    types: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    description: str = ""


class MatrixService(BaseModel):
    name: str
    providers: list[str] = Field(default_factory=list)
    description: str = ""


class Matrix(Open):
    projects: list[MatrixProject]
    clouds: list[MatrixCloud]
    services: list[MatrixService]


class Generated(BaseModel):
    path: str
    template: str
    cloud: str | None = None
    owner: str = ""
    author: str = ""
    license: str = "none"


class Pushed(BaseModel):
    remote: str


class CloudSet(BaseModel):
    path: str
    deploy_target: str


class ServiceAdded(BaseModel):
    path: str
    provider: str


class InstallSeed(BaseModel):
    file: str
    version: str
    source: str


class InstallPlan(BaseModel):
    path: str
    language: str
    type: str
    ci: str
    detected_ci: list[str] = []
    warnings: list[str] = []
    ci_snippet: str = ""
    seeds: list[InstallSeed] = []
    created: list[str]
    kept: list[str]
    hooks_installed: bool
    hooks_preserved: list[str]
    hooks_skipped: str | None = None
    dry_run: bool


class ProjectInfo(Open):
    name: str | None = None
    type: str | None = None
    language: str | None = None


class GitflowRules(BaseModel):
    kinds: list[str]
    protected: list[str]
    base: dict[str, list[str]]
    merge_into: dict[str, str]
    branch_name: str
    commit: str
    exceptions_on_protected: list[str]


class CheckedOut(BaseModel):
    branch: str


class BranchStarted(BaseModel):
    branch: str
    base: str
    pushed: bool


class GitflowReport(BaseModel):
    branch: str
    ok: bool
    checked_commits: int
    problems: list[str]


class PullRequestPlan(BaseModel):
    head: str
    base: str
    title: str
    body: str
    commits: list[str]


class PullRequestOpened(BaseModel):
    number: int
    url: str


class HooksInstalled(BaseModel):
    installed: bool
    directory: str | None = None
    preserved: list[str]
    skipped: str | None = None


class ReleasePlan(BaseModel):
    current: str
    next: str
    changelog: str
    dry_run: bool


class DeployResult(BaseModel):
    target: str
    ok: bool
    version: str
    url: str | None = None
    error: str | None = None


class RolledBack(BaseModel):
    rolled_back_to: str


class DeployTargetRow(Open):
    name: str
    kind: str
    run_by: str
    stages: list[str] = []
    workflow: str | None = None
    job: str | None = None


class DeploymentRow(Open):
    id: str
    target: str
    kind: str
    stage: str | None = None
    version: str
    status: str
    executor: str
    synced_at: str | None = None
    url: str | None = None
    actor: str | None = None
    error: str | None = None
    started_at: str | None = None
    finished_at: str | None = None
    verified_at: str | None = None


class ScopeSpecRow(Open):
    name: str
    kind: str
    criticality: str


class ScopeSpecs(Open):
    items: list[ScopeSpecRow]
    kinds: list[str]
    criticalities: list[str]


class ScopeRow(ScopeSpecRow):
    id: str
    created_at: UtcDateTime


class Scopes(Open):
    items: list[ScopeRow]
    kinds: list[str]
    criticalities: list[str]


class ReadinessCheck(Open):
    id: str
    ok: bool
    detail: str = ""
    level: str = "target"
    severity: str = "error"
    fix: str | None = None
    target: str | None = None


class ReadinessRow(Open):
    stage: str
    status: str
    verdict: str
    ok: bool | None = None
    checks: list[ReadinessCheck] = Field(default_factory=list)
    job_id: str | None = None
    checked_at: UtcDateTime | None = None
    updated_at: UtcDateTime | None = None


class ReadinessQueued(Open):
    jobs: list[str]
    readiness: list[ReadinessRow]


class JobQueued(Open):
    job: str
    poll: str
    status: str | None = None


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


class CiHostRow(Open):
    id: str
    kind: str
    name: str
    base_url: str
    username: str | None = None
    created_at: UtcDateTime


class CiHostTest(Open):
    ok: bool
    error: str | None = None


class CiLink(Open):
    kind: str
    ci_host_id: str | None = None
    job: str = ""


class CiRunRow(Open):
    id: str
    source: str
    number: int
    status: str
    name: str | None = None
    url: str | None = None
    branch: str | None = None
    sha: str | None = None
    trigger: str | None = None
    started_at: UtcDateTime | None = None
    duration_ms: int | None = None
    synced_at: UtcDateTime


class CiRuns(Open):
    link: CiLink
    runs: list[CiRunRow]
    error: str | None = None
    total: int = 0
    page: int = 1
    per: int = 10


class CiStarted(Open):
    id: str
    url: str | None = None
    ref: str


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


class Deployments(Open):
    targets: list[DeployTargetRow]
    deployments: list[DeploymentRow]
    error: str | None = None


class Diagnosis(BaseModel):
    target: str
    ok: bool
    status: str
    url: str | None = None
    details: dict[str, str]


class WhoAmI(BaseModel):
    server: str
    user: dict[str, Any] | None = None
    organization: dict[str, Any] | None = None
    organizations: list[dict[str, Any]] | None = None
    spans_every_organization: bool
    role: str | None = None
    scope: list[str] | None = None
    limited_to: dict[str, dict[str, Any] | None]
    can: dict[str, bool]


class OrganizationRow(Open):
    id: str
    name: str
    slug: str
    role: str | None = None
    role_label: str | None = None
    permissions: dict[str, bool] = Field(default_factory=dict)
    grantable_scopes: list[str] = Field(default_factory=list)


class Named(BaseModel):
    id: str
    name: str


class AppRef(Open):
    id: str
    name: str
    registry_id: str


class ProjectRow(Open):
    id: str
    name: str
    slug: str
    description: str | None = None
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
    email: str
    role: str
    role_label: str | None = None


class InvitationRow(Open):
    id: str
    email: str | None = None
    login: str | None = None
    host_kind: str | None = None
    teams: list[str] = Field(default_factory=list)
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


class Created(Open):
    id: str
    name: str
    slug: str | None = None


class Ok(Open):
    ok: bool = True


class CurrentContext(BaseModel):
    directory: str
    remote: str | None = None
    branch: str | None = None
    organization: dict[str, Any] | None = None
    project: dict[str, Any] | None = None
    app: dict[str, Any] | None = None
    role: str | None = None
    scope: list[str] | None = None
    can: dict[str, bool] | None = None
    hint: str | None = None


class AppRow(Open):
    id: str
    name: str
    url: str
    exists: bool = True
    language: str | None = None
    type: str | None = None
    last_version: str | None = None
    branch: str | None = None


class InstallReport(Open):
    ci: str
    detected_ci: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    ci_snippet: str = ""


class AppAdded(Open):
    id: str
    registry_id: str
    name: str
    installed: list[str] | None = None
    report: InstallReport | None = None


class Removed(Open):
    removed: list[str] = Field(default_factory=list)
    repositories: list[str] = Field(default_factory=list)


class AppEntry(Open):
    id: str
    name: str
    url: str
    path: str = ""
    default_branch: str = ""
    installed: list[str] | None = None


class AppDetail(Open):
    id: str
    url: str
    default_branch: str = ""
    project: dict[str, Any] = Field(default_factory=dict)
    source_host: dict[str, Any] = Field(default_factory=dict)
    deploy: dict[str, Any] = Field(default_factory=dict)
    release: dict[str, Any] = Field(default_factory=dict)
    services: dict[str, Any] = Field(default_factory=dict)
    last_version: str | None = None
    branch: str | None = None
    latest_tag: str | None = None
    clean: bool | None = None


class Commit(Open):
    sha: str
    subject: str
    author: str | None = None
    date: str | None = None


class BranchRow(Open):
    name: str
    date: str | None = None
    kind: str | None = None
    protected: bool = False
    stable: bool = False
    problem: str | None = None


class ReleaseRow(Open):
    tag: str
    version: str
    date: str | None = None
    sha: str | None = None
    subject: str | None = None
    prerelease: bool = False
    latest: bool = False


class ReleasePreview(Open):
    current: str
    next: str
    changelog: str
    branch: str | None = None
    prerelease: bool = False
    dry_run: bool


class ManifestText(BaseModel):
    content: str


class ConfigurationChanged(Open):
    installed: list[str] | None = None


class Committed(Open):
    sha: str
    branch: str
    pushed: bool
    pull_request: dict[str, Any] | None = None


class Initialized(Open):
    id: str
    registry_id: str
    name: str
    pushed: bool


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

    @property
    def role_name(self) -> str | None:
        """The role as people read it: its label when the platform sends one."""
        return self.role_label or self.role


class Job(Open):
    id: str
    kind: str
    status: str
    attempts: int = 0
    app_id: str | None = None
    stage: str | None = None
    version: str | None = None
    error: str | None = None
    result: Any = None
    created_at: str | None = None
    updated_at: str | None = None
    finished_at: str | None = None


class LogLine(Open):
    seq: int
    line: str
    at: str | None = None


class JobLogs(Open):
    lines: list[LogLine] = Field(default_factory=list)
    next: int
    status: str
    finished: bool


class Version(Open):
    version: str
    api: str
    ready: bool = True
    database: str | None = None


class ProtectionRule(Open):
    rule: str
    label: str
    mode: str
    detail: str = ""


class ProtectionState(Open):
    host: str
    active: bool
    branches: list[str] = []
    checks: list[str] = []
    rules: list[ProtectionRule] = []
    drift: list[str] = []
    error: str | None = None
    changed_by: str | None = None
    bypass: str | None = None


class Protection(Open):
    enforce: bool
    source: str
    organization_default: bool
    branches: list[str] = []
    state: ProtectionState | None = None
    checked_at: UtcDateTime | None = None
    applied_at: UtcDateTime | None = None
    job_id: str | None = None


__all__ = [
    "Open",
    "Protection",
    "ProtectionRule",
    "ProtectionState",
    "MatrixProject",
    "MatrixCloud",
    "MatrixService",
    "Matrix",
    "Generated",
    "Pushed",
    "CloudSet",
    "ServiceAdded",
    "InstallPlan",
    "InstallReport",
    "InstallSeed",
    "ProjectInfo",
    "GitflowRules",
    "BranchStarted",
    "CheckedOut",
    "GitflowReport",
    "PullRequestPlan",
    "PullRequestOpened",
    "HooksInstalled",
    "ReleasePlan",
    "DeployResult",
    "RolledBack",
    "DeployTargetRow",
    "DeploymentRow",
    "Deployments",
    "ReadinessCheck",
    "ReadinessRow",
    "ReadinessQueued",
    "JobQueued",
    "HostRow",
    "AppHost",
    "CiHostRow",
    "CiHostTest",
    "CiLink",
    "CiRunRow",
    "CiRuns",
    "CiStarted",
    "ImportOrganization",
    "ImportOrganizations",
    "ImportRepository",
    "ImportProject",
    "ImportTeam",
    "ImportPerson",
    "ImportPreview",
    "ScopeSpecRow",
    "ScopeSpecs",
    "ScopeRow",
    "Scopes",
    "Diagnosis",
    "WhoAmI",
    "OrganizationRow",
    "Named",
    "AppRef",
    "ProjectRow",
    "TeamRow",
    "MemberRow",
    "InvitationRow",
    "Invitation",
    "PluginOptions",
    "Created",
    "Ok",
    "CurrentContext",
    "AppRow",
    "AppAdded",
    "Removed",
    "AppEntry",
    "AppDetail",
    "Commit",
    "BranchRow",
    "ReleaseRow",
    "ReleasePreview",
    "ManifestText",
    "ConfigurationChanged",
    "Committed",
    "Initialized",
    "Me",
    "Job",
    "LogLine",
    "JobLogs",
    "Version",
]
