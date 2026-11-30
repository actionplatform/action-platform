"""Known vulnerabilities of a project's apps: the summary, one row per vulnerability, the per-app matrix, the weekly trend, accepted risks."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import UtcDateTime

Severity = Literal["critical", "high", "medium", "low", "unknown"]
Filter = Literal["all", "prod", "fixable", "fixed"]
Status = Literal["open", "fix_merged", "released", "fixed"]
DependencyScope = Literal["runtime", "dev", "unknown"]


class SecuritySummary(BaseModel):
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    total: int = 0
    in_production: int = 0
    fixable: int = 0
    median_days_to_fix: int | None = None


class SecurityFilters(BaseModel):
    all: int = 0
    prod: int = 0
    fixable: int = 0
    fixed: int = 0


class SecurityRef(BaseModel):
    kind: Literal["branch", "scope"]
    name: str
    version: str | None = None


class FixPullRequest(BaseModel):
    number: int
    url: str


class AcceptedRiskView(BaseModel):
    reason: str
    until: date | None = None
    by: str | None = None


class VulnerableApp(BaseModel):
    """`status`: `open` while the default branch is vulnerable, `fix_merged` once it is not but no release has the fix, `released` once the newest release (`release`) has it while a scope (`deploy_to`) still runs a vulnerable one, `fixed` once every scope that ran a vulnerable version runs a fixed one, or for a development dependency as soon as the default branch no longer has it."""

    app_id: str
    name: str
    status: Status = "open"
    release: str | None = None
    deploy_to: list[str] = []
    refs: list[SecurityRef]
    path: list[str] = []
    fix_pr: FixPullRequest | None = None


class Vulnerability(BaseModel):
    """`scope`: `runtime` when any installed copy is a runtime dependency, `dev` when every copy is a development one (devDependencies, a dev group), `unknown` when the lockfile does not say. `in_production` is true only for a copy that is not a development dependency in a release a production scope runs."""

    id: str
    aliases: list[str] = []
    package: str
    ecosystem: str
    versions: list[str]
    severity: Severity
    cvss: float | None = None
    summary: str = ""
    direct: bool = False
    scope: DependencyScope = "unknown"
    fixed_in: str | None = None
    in_production: bool = False
    first_seen: UtcDateTime
    accepted_risk: AcceptedRiskView | None = None
    status: Status = "open"
    fixed_at: UtcDateTime | None = None
    apps: list[VulnerableApp]
    references: list[str] = []


class ProjectSecurity(BaseModel):
    scanned_at: UtcDateTime | None = None
    scanning: bool = False
    summary: SecuritySummary
    filters: SecurityFilters
    items: list[Vulnerability]
    total: int
    page: int
    per_page: int


class AppProduction(BaseModel):
    scope: str
    version: str | None = None


class AppSecurity(BaseModel):
    app_id: str
    name: str
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    production: AppProduction | None = None
    sources: list[str] = []
    scanned_at: UtcDateTime | None = None
    error: str | None = None


class AppSecurityList(BaseModel):
    items: list[AppSecurity]


class SecurityWeek(BaseModel):
    start: date
    opened: int
    fixed: int


class SecurityTrend(BaseModel):
    weeks: list[SecurityWeek]


class SecurityScanQueued(BaseModel):
    jobs: list[str]


class SecurityScanState(BaseModel):
    scanning: bool
    scanned_at: UtcDateTime | None = None


class AcceptRiskRequest(BaseModel):
    vuln_id: str = Field(min_length=1, max_length=255)
    app_id: str | None = None
    reason: str = Field(min_length=1, max_length=2000)
    until: date | None = None


class AcceptedRisk(BaseModel):
    vuln_id: str
    app_id: str | None = None
    reason: str
    until: date | None = None
    by: str | None = None


class FixPromptView(BaseModel):
    markdown: str


class SecurityFixRequest(BaseModel):
    app_id: str = Field(min_length=1, max_length=255)


class SecurityFixQueued(BaseModel):
    """A `security_fix` job to follow, or the fix pull request already open for the app."""

    job_id: str | None = None
    pull_request: FixPullRequest | None = None
