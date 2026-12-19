"""Projects and the apps registered in them, with what was imported for each."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import Named, SourceCredentials, SourceSpec, UtcDateTime


class InstallSpec(BaseModel):
    type: str = "web"
    language: str | None = None
    ci: str | None = None


class InstallReport(BaseModel):
    ci: str
    detected_ci: list[str] = []
    warnings: list[str] = []
    ci_snippet: str = ""


class AddAppRequest(BaseModel):
    url: str
    name: str | None = None
    install: InstallSpec | None = None
    credentials: SourceCredentials | None = None


class SyncRequest(BaseModel):
    credentials: SourceCredentials | None = None
    reset: bool = False


class InitRequest(BaseModel):
    type: str
    stack: str | None = None
    template: str | None = None
    name: str
    description: str = ""
    package_name: str | None = None
    github_owner: str | None = None
    author: str | None = None
    license: str = "none"
    ci: str | None = None
    cloud: str | None = None
    git_init: bool = True
    push: bool = True
    private: bool = True
    source: SourceSpec | None = None
    credentials: SourceCredentials | None = None


class InitResult(BaseModel):
    id: str
    name: str
    url: str
    template: str
    cloud: str | None = None
    pushed: bool


class Installed(BaseModel):
    installed: list[str]
    report: InstallReport | None = None


class AppInProject(BaseModel):
    id: str
    name: str
    registry_id: str
    source_host_id: str | None = None
    last_synced_at: UtcDateTime | None = None
    tearing_down: bool = False
    ci: str | None = None
    archived_at: UtcDateTime | None = None
    url: str | None = None
    default_branch: str | None = None


class ProjectRow(BaseModel):
    id: str
    name: str
    slug: str
    description: str | None = None
    archived_at: UtcDateTime | None = None
    team: Named | None = None
    apps: list[AppInProject]
    organization: Named | None = None
    created_at: UtcDateTime | None = None
    updated_at: UtcDateTime | None = None
    tearing_down: bool = False
    role: str | None = None
    permissions: dict[str, bool] = {}


class CreateProjectRequest(BaseModel):
    name: str
    description: str | None = ""
    team_id: str | None = None


class ProjectTeam(BaseModel):
    team_id: str | None = None


class ProjectTeamRequest(BaseModel):
    project_id: str
    team_id: str | None = None


class AddAppToProject(BaseModel):
    url: str
    install: InstallSpec | None = None


class RepositoryKnown(BaseModel):
    known: bool


class AppAdded(BaseModel):
    id: str
    registry_id: str
    name: str
    installed: list[str] | None = None
    report: InstallReport | None = None


class InitAppInProject(InitRequest):
    source_host_id: str | None = None
    template_source: str | None = None


class AppInitialized(BaseModel):
    id: str
    registry_id: str
    name: str
    pushed: bool


class AppHostRequest(BaseModel):
    source_host_id: str | None = None


class ReleaseRow(BaseModel):
    id: str
    tag: str
    component: str = ""
    version: str = ""
    name: str | None = None
    body: str | None = None
    url: str | None = None
    author: str | None = None
    sha: str | None = None
    prerelease: bool
    draft: bool
    published_at: UtcDateTime | None = None
    source: str
    synced_at: UtcDateTime
    readiness: dict[str, str] = {}


class ScopeRow(BaseModel):
    id: str
    name: str
    kind: str
    criticality: str
    created_at: UtcDateTime


class ScopeHealthRow(BaseModel):
    name: str
    state: str
    configured: bool
    url: str | None = None
    status_code: int | None = None
    latency_ms: int | None = None
    detail: str | None = None
    checked_at: UtcDateTime | None = None


class ScopeHealthPage(BaseModel):
    items: list[ScopeHealthRow]


class ScopeHealthRequest(BaseModel):
    url: str | None = None


class ScopeRequest(BaseModel):
    name: str | None = None
    kind: str | None = None
    criticality: str = "low"


class ScopeDestroyRequest(BaseModel):
    target: str | None = Field(None, max_length=255)


class ScopeDestroyQueued(BaseModel):
    job: str
    status: str
    poll: str


class Scopes(BaseModel):
    items: list[ScopeRow]
    kinds: list[str]
    criticalities: list[str]
    default_kind: str = "web"


class ReadinessCheck(BaseModel):
    id: str
    ok: bool
    detail: str = ""
    level: str = "target"
    severity: str = "error"
    fix: str | None = None
    target: str | None = None


class ReadinessRow(BaseModel):
    stage: str
    status: str
    verdict: str
    ok: bool | None = None
    checks: list[ReadinessCheck] = []
    job_id: str | None = None
    checked_at: UtcDateTime | None = None
    updated_at: UtcDateTime | None = None


class ReadinessPromptView(BaseModel):
    markdown: str


class ReadinessRequest(BaseModel):
    stage: str | None = None
    strategy: str | None = None


class ReadinessQueued(BaseModel):
    jobs: list[str]
    readiness: list[ReadinessRow]


class PullRequestRow(BaseModel):
    id: str
    number: int
    title: str
    url: str
    author: str | None = None
    head: str
    base: str
    state: str
    draft: bool
    created_at: UtcDateTime
    updated_at: UtcDateTime
    merged_at: UtcDateTime | None = None
    source: str


class Imports(BaseModel):
    releases: list[ReleaseRow]
    pull_requests: list[PullRequestRow]
    errors: dict[str, str | None] = {}


class ReleasePage(BaseModel):
    items: list[ReleaseRow]
    total: int
    page: int
    per: int


class PullRequestPage(BaseModel):
    items: list[PullRequestRow]
    total: int
    page: int
    per: int


class AppInstall(BaseModel):
    app_id: str
    type: str | None = None
    language: str | None = None
    ci: str | None = None


class ProjectInstallRequest(BaseModel):
    apps: list[str | AppInstall] = []
    type: str = "web"
    ci: str | None = None
    language: str | None = None
    code: str = "platform"
    dry_run: bool = True

    def app_ids(self) -> list[str]:
        return [a if isinstance(a, str) else a.app_id for a in self.apps]

    def chosen(self) -> list[str]:
        """The settings the request names itself, not left to their defaults: only these can differ from an installed app's platform.toml."""
        return sorted(
            name
            for name in ("type", "ci", "language")
            if name in self.model_fields_set and getattr(self, name) is not None
        )

    def overrides(self) -> dict[str, dict[str, str]]:
        return {
            a.app_id: fields
            for a in self.apps
            if not isinstance(a, str)
            and (fields := a.model_dump(exclude={"app_id"}, exclude_none=True))
        }


class InstallQueued(BaseModel):
    job: str
    poll: str


class ProjectInstallPlanApp(BaseModel):
    app_id: str
    name: str
    state: str
    reason: str | None = None
    skipped: bool = False
    settings: dict[str, str] | None = None
    plan: dict[str, Any] | None = None


class ProjectInstallPlan(BaseModel):
    job: str
    finished_at: UtcDateTime | None = None
    branch: str | None = None
    apps: list[ProjectInstallPlanApp]


class AdoptionPullRequest(BaseModel):
    number: int
    url: str


class AdoptionRow(BaseModel):
    app_id: str
    name: str
    registry_id: str
    state: str
    reason: str | None = None
    type: str | None = None
    language: str | None = None
    ci: str | None = None
    change: str | None = None
    version: str | None = None
    branch: str | None = None
    pull_request: AdoptionPullRequest | None = None
    checked_at: UtcDateTime | None = None


class MoveAppRequest(BaseModel):
    project: str
    dry_run: bool = False


class MoveAppsRequest(BaseModel):
    apps: list[str]
    project: str
    dry_run: bool = False


class ProjectRef(BaseModel):
    id: str
    name: str
    slug: str


class AppMove(BaseModel):
    id: str
    registry_id: str
    name: str
    from_project: ProjectRef
    to_project: ProjectRef
    moved: bool


class AppsMoved(BaseModel):
    dry_run: bool
    project: ProjectRef
    apps: list[AppMove]


class AppRemoval(BaseModel):
    id: str
    registry_id: str
    name: str
    scopes: int
    deployments: int
    readiness: int
    vulnerabilities: int
    scanned: bool
    jobs: int
    ci_link: bool
    code_host: bool
    protection: bool
    adoption: bool
    open_sessions: int = 0
    drafts: bool
    manifest: bool | None
    lost: list[str]
    warnings: list[str]


ArchivedFilter = Literal["exclude", "include", "only"]


class Archived(BaseModel):
    archived: bool
