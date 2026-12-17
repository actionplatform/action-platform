"""`POST /live/events`: a batch from one machine, applied in `seq` order in one transaction, each event checked on its own."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from pydantic import ValidationError

from action_platform.core.ai.masking import SecretMasker
from app.core.db.models import Project
from app.core.errors import ServiceError
from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.core.shared.urls import GitUrl
from app.modules.live.models import (
    LiveLogLine,
    LiveMachine,
    LiveRoutine,
    LiveRoutineRun,
    LiveTask,
    LiveTaskStage,
    LiveTaskStep,
)
from app.modules.live.repositories import LiveStore
from app.modules.live.schemas import (
    DATA,
    Batch,
    BatchResult,
    EventIn,
    Heartbeat,
    Reason,
    Rejection,
    RoutineRun,
    RoutineUpsert,
    TaskCreated,
    TaskFinished,
    TaskLinks,
    TaskLog,
    TaskStage,
    TaskStep,
)
from app.shared.db import DbSession

MAX_EVENTS = 500
MAX_BYTES = 256 * 1024
MAX_LINE_BYTES = 2048
MAX_LINES = 5000
TRUNCATED = "[log truncated]"


class BatchTooLarge(ServiceError):
    status = 413
    code = "batch_too_large"


class Rejected(Exception):
    def __init__(self, reason: Reason) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Publisher:
    """The person the token belongs to, and whether they may publish into a project."""

    person_id: str
    may_publish: Callable[[Project], bool]


@dataclass
class Applied:
    accepted: int = 0
    duplicates: int = 0
    rejected: list[Rejection] = field(default_factory=list)


def utc(value: datetime) -> datetime:
    """A timestamp from Studio as the naive UTC the database stores."""
    if value.tzinfo is None:
        return value

    return value.astimezone(timezone.utc).replace(tzinfo=None)


def clip(text: str, limit: int = MAX_LINE_BYTES) -> str:
    return text.encode("utf-8")[:limit].decode("utf-8", errors="ignore")


def check_bytes(size: int) -> None:
    if size > MAX_BYTES:
        raise BatchTooLarge(
            f"the batch is {size} bytes; send at most {MAX_BYTES} bytes (256 KB) per call"
        )


def check_events(count: int) -> None:
    if count > MAX_EVENTS:
        raise BatchTooLarge(
            f"the batch holds {count} events; send at most {MAX_EVENTS} per call"
        )


class LiveIngest:
    def __init__(self, db: DbSession, masker: SecretMasker | None = None) -> None:
        self.store = LiveStore(db)
        self.masker = masker or SecretMasker()
        self._repositories: dict[str, str] | None = None
        self._projects: dict[str, Project | None] = {}

    def apply(
        self, organization_id: str, publisher: Publisher, batch: Batch
    ) -> BatchResult:
        """Every event above the machine's `last_seq`, in `seq` order; one below it is a duplicate and changes nothing."""
        check_events(len(batch.events))
        moment = now()
        machine = self._machine(organization_id, publisher, batch, moment)
        applied = Applied()

        for event in sorted(batch.events, key=lambda e: e.seq):
            if event.seq <= machine.last_seq:
                applied.duplicates += 1
                continue

            machine.last_seq = event.seq

            try:
                self._apply(organization_id, publisher, machine, event)
            except Rejected as refused:
                applied.rejected.append(Rejection(seq=event.seq, reason=refused.reason))
                continue

            applied.accepted += 1

        self._announce(machine, moment)

        return BatchResult(
            accepted=applied.accepted,
            duplicates=applied.duplicates,
            rejected=applied.rejected,
            last_seq=machine.last_seq,
        )

    def _machine(
        self,
        organization_id: str,
        publisher: Publisher,
        batch: Batch,
        moment: datetime,
    ) -> LiveMachine:
        given = batch.machine
        row = self.store.machine_for_update(organization_id, given.id)

        if row is None:
            row = self.store.add_machine(
                organization_id, given.id, publisher.person_id, moment
            )

        row.person_id = publisher.person_id
        row.name = given.name
        row.os = given.os
        row.studio_version = given.studio_version
        row.last_seen_at = moment

        return row

    def _announce(self, machine: LiveMachine, moment: datetime) -> None:
        if machine.online:
            return

        machine.online = True
        self.store.record(
            machine.organization_id,
            "machine.online",
            machine.machine_id,
            {"machine_id": machine.machine_id, "at": moment.isoformat()},
            moment,
            person_id=machine.person_id,
            machine_id=machine.machine_id,
        )

    def _project(self, organization_id: str, remote: str) -> Project | None:
        if self._repositories is None:
            self._repositories = {
                GitUrl(url).key: project_id
                for url, project_id in self.store.repositories(organization_id)
            }

        project_id = self._repositories.get(GitUrl(remote).key)

        if project_id is None:
            return None

        if project_id not in self._projects:
            self._projects[project_id] = self.store.project(organization_id, project_id)

        return self._projects[project_id]

    def _apply(
        self,
        organization_id: str,
        publisher: Publisher,
        machine: LiveMachine,
        event: EventIn,
    ) -> None:
        model = DATA.get(event.type)

        if model is None:
            raise Rejected("invalid")

        try:
            data = model.model_validate(event.data)
        except ValidationError:
            raise Rejected("invalid") from None

        at = utc(event.at)

        if isinstance(data, Heartbeat):
            self._heartbeat(machine, data, at)

            return

        if event.app is None:
            raise Rejected("invalid")

        project = self._project(organization_id, event.app.remote)

        if project is None:
            raise Rejected("project_not_found")

        setting = self.store.setting(project.id)

        if setting is None or not setting.enabled:
            raise Rejected("sharing_off")

        if not publisher.may_publish(project):
            raise Rejected("no_permission")

        context = Context(self.store, machine, project, event.app.name, at)
        HANDLERS[event.type](self, context, data)

    def _heartbeat(self, machine: LiveMachine, data: Heartbeat, at: datetime) -> None:
        machine.running_tasks = data.running_tasks
        machine.active_routines = data.active_routines
        self.store.record(
            machine.organization_id,
            "machine.heartbeat",
            machine.machine_id,
            {
                "machine_id": machine.machine_id,
                "running_tasks": data.running_tasks,
                "active_routines": data.active_routines,
                "at": at.isoformat(),
            },
            machine.last_seen_at,
            person_id=machine.person_id,
            machine_id=machine.machine_id,
        )

    def _task_created(self, context: Context, data: TaskCreated) -> None:
        row = context.existing_task(data.task_id)

        if row is not None and row.project_id != context.project.id:
            raise Rejected("invalid")

        routine_key = None

        if data.source.kind == "routine" and data.source.routine_id:
            routine = self.store.routine(
                context.organization_id,
                context.machine.machine_id,
                data.source.routine_id,
            )
            routine_key = routine.id if routine is not None else None

        if row is None:
            row = LiveTask(
                id=new_id(),
                organization_id=context.organization_id,
                project_id=context.project.id,
                app_name=context.app_name,
                machine_id=context.machine.machine_id,
                task_id=data.task_id,
                title=data.title,
                source_kind=data.source.kind,
                status="running",
                person_id=context.machine.person_id,
                started_at=context.at,
            )
            self.store.add(row)

        row.title = data.title
        row.source_kind = data.source.kind
        row.routine_key = routine_key
        context.emit(
            "task.created",
            row,
            title=row.title,
            status=row.status,
            source=row.source_kind,
            app_name=row.app_name,
        )

    def _task_stage(self, context: Context, data: TaskStage) -> None:
        row = context.task(data.task_id)
        row.stage = data.stage
        last = self.store.last_stage(row.id) if data.step else None

        if last is None or (last.stage, last.status) != (data.stage, data.status):
            self.store.add(
                LiveTaskStage(
                    task_id=row.id, stage=data.stage, status=data.status, at=context.at
                )
            )

        extra = self._step(context, row, data.step) if data.step else {}
        context.emit("task.stage", row, stage=data.stage, status=data.status, **extra)

    def _step(self, context: Context, row: LiveTask, given: TaskStep) -> dict[str, Any]:
        values = {
            "title": self._text(given.title),
            "tool": self._text(given.tool) if given.tool else None,
            "effect": given.effect,
            "status": given.status,
            "output": self._text(given.output) if given.output else None,
            "error": self._text(given.error) if given.error else None,
            "at": context.at,
        }
        step = self.store.step(row.id, given.app_name, given.step_id)

        if step is None:
            self.store.add(
                LiveTaskStep(
                    task_id=row.id,
                    app_name=given.app_name,
                    step_id=given.step_id,
                    **values,
                )
            )
        else:
            for name, value in values.items():
                setattr(step, name, value)

        return {
            "step": {
                "step_id": given.step_id,
                "app_name": given.app_name,
                "title": values["title"],
                "tool": values["tool"],
                "effect": given.effect,
                "status": given.status,
            }
        }

    def _text(self, value: str) -> str:
        return self.masker.redact(clip(value))

    def _task_log(self, context: Context, data: TaskLog) -> None:
        row = context.task(data.task_id)
        count = self.store.line_count(row.id)
        first = count + 1

        for line in data.lines:
            if count > MAX_LINES:
                break

            count += 1
            text = TRUNCATED if count > MAX_LINES else self._text(line.text)
            self.store.add(
                LiveLogLine(
                    task_id=row.id,
                    line_no=count,
                    at=utc(line.at),
                    text=text,
                    step_id=data.step_id,
                )
            )

        if count >= first:
            context.emit("task.log", row, **{"from": first, "to": count})

    def _task_links(self, context: Context, data: TaskLinks) -> None:
        row = context.task(data.task_id)

        if data.issue_url is not None:
            row.issue_url = data.issue_url

        if data.pull_request_url is not None:
            row.pull_request_url = data.pull_request_url

        context.emit(
            "task.links",
            row,
            issue_url=row.issue_url,
            pull_request_url=row.pull_request_url,
        )

    def _task_finished(self, context: Context, data: TaskFinished) -> None:
        row = context.task(data.task_id)
        row.status = data.outcome
        row.finished_at = context.at
        row.summary = self.masker.redact(data.summary) or None
        context.emit("task.finished", row, outcome=data.outcome)

    def _routine_upsert(self, context: Context, data: RoutineUpsert) -> None:
        row = self.store.routine(
            context.organization_id, context.machine.machine_id, data.routine_id
        )
        values = {
            "project_id": context.project.id,
            "person_id": context.machine.person_id,
            "name": data.name,
            "schedule_label": data.schedule_label,
            "cron": data.cron,
            "state": data.state,
            "autonomy": data.autonomy,
            "app_names": json.dumps(data.app_names),
            "skill_names": json.dumps(data.skill_names),
            "next_run_at": utc(data.next_run_at) if data.next_run_at else None,
        }

        if row is None:
            row = LiveRoutine(
                id=new_id(),
                organization_id=context.organization_id,
                machine_id=context.machine.machine_id,
                routine_id=data.routine_id,
                **values,
            )
            self.store.add(row)
        else:
            for name, value in values.items():
                setattr(row, name, value)

        context.emit_routine(
            "routine.upsert",
            row,
            name=row.name,
            state=row.state,
            next_run_at=row.next_run_at.isoformat() if row.next_run_at else None,
        )

    def _routine_run(self, context: Context, data: RoutineRun) -> None:
        row = self.store.routine(
            context.organization_id, context.machine.machine_id, data.routine_id
        )

        if row is None or row.project_id != context.project.id:
            raise Rejected("invalid")

        row.last_run_at = context.at
        self.store.add(
            LiveRoutineRun(
                routine_id=row.id,
                run_id=data.run_id,
                status=data.status,
                task_ids=json.dumps(data.task_ids),
                reason=data.reason,
                at=context.at,
            )
        )
        context.emit_routine("routine.run", row, run_id=data.run_id, status=data.status)


@dataclass
class Context:
    """What applying one event needs: the store, the machine, the project the event resolved to, the app name and the moment Studio gave; the stream's row carries the moment the call arrived."""

    store: LiveStore
    machine: LiveMachine
    project: Project
    app_name: str
    at: datetime

    @property
    def organization_id(self) -> str:
        return self.machine.organization_id

    def existing_task(self, task_id: str) -> LiveTask | None:
        return self.store.task(self.organization_id, self.machine.machine_id, task_id)

    def task(self, task_id: str) -> LiveTask:
        """The task the event names, created earlier on this machine and in this project."""
        row = self.existing_task(task_id)

        if row is None or row.project_id != self.project.id:
            raise Rejected("invalid")

        return row

    def emit(self, type: str, row: LiveTask, **payload: Any) -> None:
        self.store.record(
            self.organization_id,
            type,
            row.id,
            {"task_key": row.id, **payload, "at": self.at.isoformat()},
            self.machine.last_seen_at,
            project_id=row.project_id,
            person_id=row.person_id,
            machine_id=row.machine_id,
        )

    def emit_routine(self, type: str, row: LiveRoutine, **payload: Any) -> None:
        self.store.record(
            self.organization_id,
            type,
            row.id,
            {"routine_key": row.id, **payload, "at": self.at.isoformat()},
            self.machine.last_seen_at,
            project_id=row.project_id,
            person_id=row.person_id,
            machine_id=row.machine_id,
        )


HANDLERS: dict[str, Callable[[LiveIngest, Context, Any], None]] = {
    "task.created": LiveIngest._task_created,
    "task.stage": LiveIngest._task_stage,
    "task.log": LiveIngest._task_log,
    "task.links": LiveIngest._task_links,
    "task.finished": LiveIngest._task_finished,
    "routine.upsert": LiveIngest._routine_upsert,
    "routine.run": LiveIngest._routine_run,
}
