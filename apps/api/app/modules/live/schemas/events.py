"""The batch Studio publishes through the CLI, and what each event type carries. Nothing else is accepted: no prompt, no skill body, no file content."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Reason = Literal["project_not_found", "sharing_off", "no_permission", "invalid"]
Id = Annotated[str, Field(min_length=1, max_length=64)]
Name = Annotated[str, Field(min_length=1, max_length=200)]
Names = Annotated[list[Name], Field(max_length=50)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MachineIn(Strict):
    id: Id
    name: Name
    os: str = Field(default="", max_length=32)
    studio_version: str = Field(default="", max_length=32)


class AppIn(Strict):
    name: Name
    remote: str = Field(min_length=1, max_length=500)


class EventIn(Strict):
    """One event: `seq` grows by one per machine; `app` names the repository the event belongs to (none for a heartbeat)."""

    seq: int = Field(ge=1)
    type: str = Field(min_length=1, max_length=32)
    at: datetime
    app: AppIn | None = None
    data: dict[str, Any] = Field(default_factory=dict)


class Batch(Strict):
    """What `POST /live/events` takes: at most 500 events and 256 KB."""

    machine: MachineIn
    events: list[EventIn]


class Rejection(BaseModel):
    seq: int
    reason: Reason


class BatchResult(BaseModel):
    """`last_seq` is the highest `seq` the server has from this machine."""

    accepted: int
    duplicates: int
    rejected: list[Rejection]
    last_seq: int


class TaskSource(Strict):
    kind: Literal["manual", "routine"]
    routine_id: str | None = Field(default=None, max_length=64)
    run_id: str | None = Field(default=None, max_length=64)


class TaskCreated(Strict):
    task_id: Id
    title: str = Field(min_length=1, max_length=300)
    source: TaskSource
    app_names: Names = []


StepEffect = Literal["read", "local", "externalReversible", "externalIrreversible"]
StepStatus = Literal["pending", "waiting", "running", "done", "failed", "refused"]


class TaskStep(Strict):
    """A step of the task's plan; `app_name` and `step_id` identify it within the task, and the latest event replaces the earlier ones."""

    step_id: Id
    app_name: Name
    title: str
    tool: str | None = None
    effect: StepEffect
    status: StepStatus
    output: str | None = None
    error: str | None = None


class TaskStage(Strict):
    task_id: Id
    stage: Literal["decide", "implement", "issue", "pull_request", "review"]
    status: Literal["started", "done", "failed"]
    step: TaskStep | None = None


class LogLineIn(Strict):
    at: datetime
    text: str


class TaskLog(Strict):
    task_id: Id
    step_id: Id | None = None
    lines: list[LogLineIn] = Field(max_length=1000)


class TaskLinks(Strict):
    task_id: Id
    issue_url: str | None = Field(
        default=None, max_length=500, pattern=r"^https?://\S+$"
    )
    pull_request_url: str | None = Field(
        default=None, max_length=500, pattern=r"^https?://\S+$"
    )


class TaskFinished(Strict):
    task_id: Id
    outcome: Literal["done", "failed", "cancelled"]
    summary: str = Field(default="", max_length=2000)


class RoutineUpsert(Strict):
    routine_id: Id
    name: Name
    schedule_label: str = Field(default="", max_length=200)
    cron: str = Field(default="", max_length=128)
    state: Literal["active", "paused", "archived"]
    autonomy: Literal["ask", "safe", "full"]
    app_names: Names = []
    skill_names: Names = []
    next_run_at: datetime | None = None


class RoutineRun(Strict):
    routine_id: Id
    run_id: Id
    status: Literal["started", "finished", "skipped"]
    task_ids: list[str] = Field(default_factory=list, max_length=100)
    reason: str | None = Field(default=None, max_length=500)


class Heartbeat(Strict):
    running_tasks: int = Field(ge=0)
    active_routines: int = Field(ge=0)


DATA: dict[str, type[Strict]] = {
    "task.created": TaskCreated,
    "task.stage": TaskStage,
    "task.log": TaskLog,
    "task.links": TaskLinks,
    "task.finished": TaskFinished,
    "routine.upsert": RoutineUpsert,
    "routine.run": RoutineRun,
    "machine.heartbeat": Heartbeat,
}
