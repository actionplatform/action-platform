"""What the live reads answer: tasks, their stages and lines, routines and their runs, machines, a project's settings and the publisher's status."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.common import UtcDateTime

Detail = Literal["status", "logs"]
Audience = Literal["me", "team", "project", "org"]


class Named(BaseModel):
    id: str
    name: str


class TaskSourceView(BaseModel):
    kind: str
    routine_key: str | None = None


class TaskLinksView(BaseModel):
    issue_url: str | None = None
    pull_request_url: str | None = None


class TaskView(BaseModel):
    """`key` is the task's id on the platform, `task_id` the one Studio gave it; `detail` is what the caller may see of it."""

    key: str
    task_id: str
    title: str
    status: str
    stage: str | None
    source: TaskSourceView
    machine: Named
    project: Named
    app_name: str
    started_at: UtcDateTime
    finished_at: UtcDateTime | None
    elapsed_seconds: int
    links: TaskLinksView
    summary: str | None
    detail: Detail


class StageView(BaseModel):
    stage: str
    status: str
    at: UtcDateTime


class StepView(BaseModel):
    """A step in the order it first appeared; `output` and `error` are text, so the caller gets them only with log detail."""

    step_id: str
    app_name: str
    title: str
    tool: str | None = None
    effect: str
    status: str
    output: str | None = None
    error: str | None = None
    at: UtcDateTime


class TaskDetail(TaskView):
    stages: list[StageView]
    steps: list[StepView] = []


class TaskPage(BaseModel):
    """Newest first; `next_cursor` reads the next page, none on the last."""

    items: list[TaskView]
    next_cursor: str | None = None


class LogLineView(BaseModel):
    line_no: int
    at: UtcDateTime
    text: str
    step_id: str | None = None


class LogPage(BaseModel):
    """`detail` is `status_only`, with no lines, when the caller may see the task but not its output; `next_after` continues after the last line returned."""

    lines: list[LogLineView]
    detail: Literal["logs", "status_only"]
    next_after: int | None = None


class RoutineView(BaseModel):
    key: str
    routine_id: str
    name: str
    schedule_label: str
    cron: str
    state: str
    autonomy: str
    app_names: list[str]
    skill_names: list[str]
    next_run_at: UtcDateTime | None
    last_run_at: UtcDateTime | None
    machine: Named
    online: bool
    project: Named


class Routines(BaseModel):
    items: list[RoutineView]


class RunView(BaseModel):
    run_id: str
    status: str
    task_ids: list[str]
    reason: str | None
    at: UtcDateTime


class Runs(BaseModel):
    items: list[RunView]


class MachineView(BaseModel):
    """`id` is the id Studio generated for the machine; `online` means a heartbeat in the last 90 seconds."""

    id: str
    name: str
    os: str
    studio_version: str
    online: bool
    last_seen_at: UtcDateTime
    running_tasks: int
    active_routines: int


class Machines(BaseModel):
    items: list[MachineView]


class LiveSettings(BaseModel):
    """Whether the project shares its live activity, with whom, and whether log lines go with it."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    audience: Audience = "team"
    detail: Detail = "status"


class PublishProject(BaseModel):
    id: str
    name: str
    enabled: bool


class LiveStatus(BaseModel):
    """Whether the caller may publish from Studio, and which of the projects they reach share."""

    can_publish: bool
    projects: list[PublishProject]
