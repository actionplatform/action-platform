"""The organization's dashboard and a release's timeline."""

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
