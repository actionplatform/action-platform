"""What the hosted API answers with, as pydantic models — the MCP tools' output schemas and the remote client's types. Names match the API's OpenAPI components; a contract test in apps/api keeps them level."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any, Optional, Union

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
    stack: Optional[str] = None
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
    cloud: Optional[str] = None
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
    hooks_skipped: Optional[str] = None
    dry_run: bool


class ProjectInfo(Open):
    name: Optional[str] = None
    type: Optional[str] = None
    language: Optional[str] = None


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
    directory: Optional[str] = None
    preserved: list[str]
    skipped: Optional[str] = None


class ReleasePlan(BaseModel):
    current: str
    next: str
    changelog: str
    dry_run: bool


class DeployResult(BaseModel):
    target: str
    ok: bool
    version: str
    url: Optional[str] = None
    error: Optional[str] = None


class RolledBack(BaseModel):
    rolled_back_to: str


class DeployTargetRow(Open):
    name: str
    kind: str
    run_by: str
    stages: list[str] = []
    workflow: Optional[str] = None
    job: Optional[str] = None


class DeploymentRow(Open):
    id: str
    target: str
    kind: str
    stage: Optional[str] = None
    version: str
    status: str
    executor: str
    synced_at: Optional[str] = None
    url: Optional[str] = None
    actor: Optional[str] = None
    error: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    verified_at: Optional[str] = None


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
    fix: Optional[str] = None
    target: Optional[str] = None


class ReadinessRow(Open):
    stage: str
    status: str
    verdict: str
    ok: Optional[bool] = None
    checks: list[ReadinessCheck] = Field(default_factory=list)
    job_id: Optional[str] = None
    checked_at: Optional[UtcDateTime] = None
    updated_at: Optional[UtcDateTime] = None


class ReadinessQueued(Open):
    jobs: list[str]
    readiness: list[ReadinessRow]


class JobQueued(Open):
    job: str
    poll: str
    status: Optional[str] = None


class HostRow(Open):
    id: str
    kind: str
    name: str
    base_url: Optional[str] = None
    username: Optional[str] = None
    default_owner: Optional[str] = None
    auth_kind: str
    login: Optional[str] = None
    created_at: UtcDateTime


class AppHost(Open):
    source_host_id: Optional[str] = None


class CiHostRow(Open):
    id: str
    kind: str
    name: str
    base_url: str
    username: Optional[str] = None
    created_at: UtcDateTime


class CiHostTest(Open):
    ok: bool
    error: Optional[str] = None


class CiLink(Open):
    kind: str
    ci_host_id: Optional[str] = None
    job: str = ""


class CiRunRow(Open):
    id: str
    source: str
    number: int
    status: str
    name: Optional[str] = None
    url: Optional[str] = None
    branch: Optional[str] = None
    sha: Optional[str] = None
    trigger: Optional[str] = None
    started_at: Optional[UtcDateTime] = None
    duration_ms: Optional[int] = None
    synced_at: UtcDateTime


class CiRuns(Open):
    link: CiLink
    runs: list[CiRunRow]
    error: Optional[str] = None
    total: int = 0
    page: int = 1
    per: int = 10


class CiStarted(Open):
    id: str
    url: Optional[str] = None
    ref: str


class ImportOrganization(Open):
    login: str
    name: str
    kind: str
    avatar: Optional[str] = None


class ImportOrganizations(Open):
    organizations: list[ImportOrganization]
    install_url: Optional[str] = None


class ImportRepository(Open):
    full_name: str
    name: str
    description: Optional[str] = None
    private: bool
    archived: bool
    fork: bool
    language: Optional[str] = None
    default_branch: str
    url: str
    pushed_at: Optional[str] = None
    imported_as: Optional[str] = None


class ImportProject(Open):
    number: Union[int, str]
    title: str
    description: Optional[str] = None
    closed: bool
    url: Optional[str] = None
    repositories: list[str]
    exists: bool


class ImportTeam(Open):
    slug: str
    name: str
    description: Optional[str] = None
    members: list[str]
    repositories: list[str]
    exists: bool


class ImportPerson(Open):
    login: str
    name: str
    email: Optional[str] = None
    avatar: Optional[str] = None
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
    error: Optional[str] = None


class Diagnosis(BaseModel):
    target: str
    ok: bool
    status: str
    url: Optional[str] = None
    details: dict[str, str]


class WhoAmI(BaseModel):
    server: str
    user: Optional[dict[str, Any]] = None
    organization: Optional[dict[str, Any]] = None
    organizations: Optional[list[dict[str, Any]]] = None
    spans_every_organization: bool
    role: Optional[str] = None
    scope: Optional[list[str]] = None
    limited_to: dict[str, Optional[dict[str, Any]]]
    can: dict[str, bool]


class OrganizationRow(Open):
    id: str
    name: str
    slug: str
    role: Optional[str] = None
    role_label: Optional[str] = None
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
    description: Optional[str] = None
    team: Optional[Named] = None
    apps: list[AppRef] = Field(default_factory=list)
    organization: Optional[Named] = None


class TeamRow(Open):
    id: str
    name: str
    slug: str
    description: Optional[str] = None
    members: list[dict[str, Any]] = Field(default_factory=list)
    projects: list[Named] = Field(default_factory=list)


class MemberRow(Open):
    user_id: str
    name: str
    email: str
    role: str
    role_label: Optional[str] = None


class InvitationRow(Open):
    id: str
    email: Optional[str] = None
    login: Optional[str] = None
    host_kind: Optional[str] = None
    teams: list[str] = Field(default_factory=list)
    role: Optional[str] = None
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
    slug: Optional[str] = None


class Ok(Open):
    ok: bool = True


class CurrentContext(BaseModel):
    directory: str
    remote: Optional[str] = None
    branch: Optional[str] = None
    organization: Optional[dict[str, Any]] = None
    project: Optional[dict[str, Any]] = None
    app: Optional[dict[str, Any]] = None
    role: Optional[str] = None
    scope: Optional[list[str]] = None
    can: Optional[dict[str, bool]] = None
    hint: Optional[str] = None


class AppRow(Open):
    id: str
    name: str
    url: str
    exists: bool = True
    language: Optional[str] = None
    type: Optional[str] = None
    last_version: Optional[str] = None
    branch: Optional[str] = None


class InstallReport(Open):
    ci: str
    detected_ci: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    ci_snippet: str = ""


class AppAdded(Open):
    id: str
    registry_id: str
    name: str
    installed: Optional[list[str]] = None
    report: Optional[InstallReport] = None


class Removed(Open):
    removed: list[str] = Field(default_factory=list)
    repositories: list[str] = Field(default_factory=list)


class AppEntry(Open):
    id: str
    name: str
    url: str
    path: str = ""
    default_branch: str = ""
    installed: Optional[list[str]] = None


class AppDetail(Open):
    id: str
    url: str
    default_branch: str = ""
    project: dict[str, Any] = Field(default_factory=dict)
    source_host: dict[str, Any] = Field(default_factory=dict)
    deploy: dict[str, Any] = Field(default_factory=dict)
    release: dict[str, Any] = Field(default_factory=dict)
    services: dict[str, Any] = Field(default_factory=dict)
    last_version: Optional[str] = None
    branch: Optional[str] = None
    latest_tag: Optional[str] = None
    clean: Optional[bool] = None


class Commit(Open):
    sha: str
    subject: str
    author: Optional[str] = None
    date: Optional[str] = None


class BranchRow(Open):
    name: str
    date: Optional[str] = None
    kind: Optional[str] = None
    protected: bool = False
    stable: bool = False
    problem: Optional[str] = None


class ReleaseRow(Open):
    tag: str
    version: str
    date: Optional[str] = None
    sha: Optional[str] = None
    subject: Optional[str] = None
    prerelease: bool = False
    latest: bool = False


class ReleasePreview(Open):
    current: str
    next: str
    changelog: str
    branch: Optional[str] = None
    prerelease: bool = False
    dry_run: bool


class ManifestText(BaseModel):
    content: str


class ConfigurationChanged(Open):
    installed: Optional[list[str]] = None


class Committed(Open):
    sha: str
    branch: str
    pushed: bool
    pull_request: Optional[dict[str, Any]] = None


class Initialized(Open):
    id: str
    registry_id: str
    name: str
    pushed: bool


class Me(Open):
    """Who a token acts as: `/api/v1/me`, before whoami shapes it for an agent."""

    user: dict[str, Any] = Field(default_factory=dict)
    organization: Optional[dict[str, Any]] = None
    organizations: Optional[list[dict[str, Any]]] = None
    role: Optional[str] = None
    role_label: Optional[str] = None
    scope: Optional[list[str]] = None
    permissions: dict[str, bool] = Field(default_factory=dict)
    project: Optional[dict[str, Any]] = None
    app: Optional[dict[str, Any]] = None

    @property
    def role_name(self) -> Optional[str]:
        """The role as people read it: its label when the platform sends one."""
        return self.role_label or self.role


class Job(Open):
    id: str
    kind: str
    status: str
    attempts: int = 0
    app_id: Optional[str] = None
    stage: Optional[str] = None
    version: Optional[str] = None
    error: Optional[str] = None
    result: Any = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    finished_at: Optional[str] = None


class LogLine(Open):
    seq: int
    line: str
    at: Optional[str] = None


class JobLogs(Open):
    lines: list[LogLine] = Field(default_factory=list)
    next: int
    status: str
    finished: bool


class Version(Open):
    version: str
    api: str
    ready: bool = True
    database: Optional[str] = None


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
    error: Optional[str] = None
    changed_by: Optional[str] = None
    bypass: Optional[str] = None


class Protection(Open):
    enforce: bool
    source: str
    organization_default: bool
    branches: list[str] = []
    state: Optional[ProtectionState] = None
    checked_at: Optional[UtcDateTime] = None
    applied_at: Optional[UtcDateTime] = None
    job_id: Optional[str] = None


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
