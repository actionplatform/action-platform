"""The organization's dashboard, the management insights and a release's timeline."""

from datetime import date

from pydantic import BaseModel

from app.schemas.ci import CiRunRow
from app.schemas.common import UtcDateTime
from app.schemas.deployments import DeploymentRow
from app.schemas.projects import PullRequestRow, ReleaseRow


class AppRef(BaseModel):
    app_id: str
    app: str
    project_id: str
    project: str


class Event(AppRef):
    kind: str
    at: UtcDateTime | None = None
    title: str
    status: str | None = None
    detail: str | None = None
    url: str | None = None


class ActiveDeployment(AppRef):
    id: str
    target: str
    kind: str
    stage: str | None = None
    version: str
    status: str
    started_at: UtcDateTime | None = None
    url: str | None = None


class Dashboard(BaseModel):
    apps: int
    deployments_today: dict[str, int]
    ci_today: dict[str, int]
    releases_week: int
    without_ci: list[AppRef]
    events: list[Event]
    in_progress: list[ActiveDeployment] = []


class AppActivity(BaseModel):
    events: list[Event]


class Timeline(BaseModel):
    release: ReleaseRow
    previous: ReleaseRow | None = None
    pull_requests: list[PullRequestRow]
    ci_runs: list[CiRunRow]
    deployments: list[DeploymentRow]


class InsightsStat(BaseModel):
    value: float | None = None
    previous: float | None = None
    delta: float | None = None
    total: int | None = None


class InsightsKpis(BaseModel):
    deploys: InsightsStat
    change_failure_rate: InsightsStat
    lead_time: InsightsStat
    time_to_restore: InsightsStat
    open_vulnerabilities: InsightsStat
    apps_on_platform: InsightsStat


class InsightsWeek(BaseModel):
    start: date
    success: int
    failed: int


class InsightsAppRef(BaseModel):
    app_id: str
    app: str
    project_id: str
    project: str


class InsightsVulnerability(InsightsAppRef):
    vuln_id: str | None = None
    package: str | None = None
    versions: list[str] | None = None
    severity: str
    open_days: int
    sla_days: int | None = None
    overdue: bool
    state: str | None = None


class InsightsStalled(InsightsAppRef):
    tag: str | None = None
    days_since_tag: int
    commits: int
    more: bool


class InsightsVulnerabilityList(BaseModel):
    items: list[InsightsVulnerability]
    total: int


class InsightsStalledList(BaseModel):
    items: list[InsightsStalled]
    total: int
    days: int


class InsightsAppList(BaseModel):
    items: list[InsightsAppRef]
    total: int


class InsightsAttention(BaseModel):
    overdue_critical: InsightsVulnerabilityList
    stalled_releases: InsightsStalledList
    without_ci: InsightsAppList
    off_platform: InsightsAppList


class InsightsProject(BaseModel):
    project_id: str
    project: str
    health: str
    apps: int
    deploys: int
    change_failure_rate: float | None = None
    lead_time: float | None = None
    critical: int
    high: int
    gitflow: float | None = None


class InsightsProjectPage(BaseModel):
    items: list[InsightsProject]
    total: int
    page: int
    per_page: int


class InsightsOverview(BaseModel):
    kpis: InsightsKpis
    weekly: list[InsightsWeek]
    attention: InsightsAttention
    projects: InsightsProjectPage


class InsightsPoint(BaseModel):
    start: date
    value: float | None = None


class InsightsDora(BaseModel):
    value: float | None = None
    tier: str | None = None
    weeks: list[InsightsPoint]


class InsightsDoraSet(BaseModel):
    deploy_frequency: InsightsDora
    lead_time: InsightsDora
    change_failure_rate: InsightsDora
    time_to_restore: InsightsDora


class InsightsStages(BaseModel):
    code_to_pr: float | None = None
    review_wait: float | None = None
    ci_and_merge: float | None = None
    merge_to_prod: float | None = None


class InsightsRelease(BaseModel):
    tag: str
    app: str
    at: UtcDateTime


class InsightsCadence(BaseModel):
    project_id: str
    project: str
    count: int
    releases: list[InsightsRelease]


class InsightsCi(InsightsAppRef):
    ci: str | None = None
    runs: int
    success_rate: float | None = None
    median_duration_ms: float | None = None
    default_branch_red: int
    open_pull_requests: int


class InsightsCiPage(BaseModel):
    items: list[InsightsCi]
    total: int
    page: int
    per_page: int


class InsightsDelivery(BaseModel):
    dora: InsightsDoraSet
    stages: InsightsStages
    cadence: list[InsightsCadence]
    ci: InsightsCiPage


class InsightsSla(BaseModel):
    severity: str
    days: int
    fixed: int
    within: int
    open: int
    overdue: int


class InsightsBucket(BaseModel):
    bucket: str
    count: int


class InsightsVulnerabilityPage(BaseModel):
    items: list[InsightsVulnerability]
    total: int
    page: int
    per_page: int
    redacted: bool


class InsightsShare(BaseModel):
    count: int
    total: int
    share: float | None = None


class InsightsGovernance(BaseModel):
    on_platform: InsightsShare
    protected_branch: InsightsShare
    conventional_commits: InsightsShare
    with_ci: InsightsShare
    deploy_by_tag: InsightsShare
    reviewed: InsightsShare


class InsightsTeamGovernance(InsightsGovernance):
    team_id: str | None = None
    team: str | None = None
    projects: int


class InsightsRisk(BaseModel):
    severity: dict[str, int]
    sla: list[InsightsSla]
    aging: list[InsightsBucket]
    vulnerabilities: InsightsVulnerabilityPage
    governance: InsightsGovernance
    by_team: list[InsightsTeamGovernance] | None = None


class Insights(BaseModel):
    scope: str
    project_id: str | None = None
    section: str
    period: int
    start: UtcDateTime
    end: UtcDateTime
    previous_start: UtcDateTime
    collecting_since: UtcDateTime | None = None
    collecting: list[str] = []
    overview: InsightsOverview | None = None
    delivery: InsightsDelivery | None = None
    risk: InsightsRisk | None = None
