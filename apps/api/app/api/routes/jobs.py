"""Jobs the API queued for the worker."""

import json
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from app.api.dependencies import (
    CallerDep,
    ProjectsRepoDep,
    QueueDep,
)
from app.core.db.models import Job
from app.core.db.models.auth import User
from app.core.shared import people
from app.schemas.common import UtcDateTime, page_bounds
from app.services.access.caller import Caller
from app.services.jobs import JobQueue
from app.services.jobs.logs import JobLogs

router = APIRouter(prefix="/api/v1", tags=["management"])


class JobOut(BaseModel):
    id: str
    kind: str
    status: str
    app_id: str | None = None
    attempts: int
    no_worker: bool = False
    waiting: str | None = None
    stage: str | None = None
    dry_run: bool | None = None
    version: str | None = None
    by: str | None = None
    started_at: UtcDateTime | None = None
    result: Any | None = None
    error: str | None = None
    created_at: UtcDateTime
    updated_at: UtcDateTime
    finished_at: UtcDateTime | None = None


class JobPage(BaseModel):
    items: list[JobOut]
    total: int
    page: int
    per: int


@router.get("/jobs/page", include_in_schema=False)
def jobs_page(
    app: str,
    caller: CallerDep,
    directory: ProjectsRepoDep,
    queue: QueueDep,
    kinds: str = "deploy,destroy",
    page: int = 1,
    per: int = 10,
) -> JobPage:
    return jobs(app, caller, directory, queue, kinds, page, per)


@router.get("/jobs/{id}")
def job(
    id: str,
    caller: CallerDep,
    directory: ProjectsRepoDep,
    queue: QueueDep,
) -> JobOut:
    found = queue.get(id)

    if found is None or not _visible(caller, directory, found):
        raise HTTPException(404, "no such job")

    view = {**JobQueue.view(found, queue.live_kinds()), "waiting": queue.waiting(found)}

    return _out(view, _users(directory, [view]))


class LogLine(BaseModel):
    seq: int
    at: UtcDateTime
    line: str


class JobLogsOut(BaseModel):
    lines: list[LogLine]
    next: int
    status: str
    kind: str = ""
    no_worker: bool = False
    waiting: str | None = None
    finished: bool


@router.get("/jobs/{id}/logs")
def job_logs(
    id: str,
    request: Request,
    caller: CallerDep,
    directory: ProjectsRepoDep,
    queue: QueueDep,
    after: int = 0,
    limit: int = 1000,
) -> JobLogsOut:
    found = queue.get(id)

    if found is None or not _visible(caller, directory, found):
        raise HTTPException(404, "no such job")

    logs = JobLogs(request.app.state.db)

    return JobLogsOut(
        **JobLogs.view(found, logs.after(id, max(0, after), limit), after),
        kind=found.kind,
        no_worker=found.status == "queued"
        and JobQueue.view(found, queue.live_kinds())["no_worker"],
        waiting=queue.waiting(found),
    )


def _visible(caller: Caller, directory: ProjectsRepoDep, job: Job) -> bool:
    """A job exists for the caller when its app's or project's project does; one about neither, or about one already gone, for an owner, an admin or whoever queued it."""
    if not job.organization_id:
        return True

    if caller.member_of(job.organization_id) is None:
        return False

    try:
        payload = json.loads(job.payload or "{}")
    except ValueError:
        payload = {}

    found = directory.app_by_id(job.app_id) if job.app_id else None
    project = (
        found[1]
        if found
        else directory.project(job.organization_id, payload.get("project_id") or "")
    )

    if project is not None:
        return caller.reaches(project, found[0].id if found else None)

    return caller.is_admin(job.organization_id) or (
        payload.get("user_id") == caller.user.id
        and not (caller.project_id or caller.app_id)
    )


def _users(directory: ProjectsRepoDep, views: list[dict]) -> dict[str, User]:
    return directory.users_by_id({v["user_id"] for v in views if v.get("user_id")})


def _out(view: dict, users: dict[str, User]) -> JobOut:
    user_id = view.pop("user_id", None)

    return JobOut(**view, by=people.label(users.get(user_id) if user_id else None))


@router.get("/jobs")
def jobs(
    app: str,
    caller: CallerDep,
    directory: ProjectsRepoDep,
    queue: QueueDep,
    kinds: str | None = None,
    page: int = 1,
    per: int = 10,
    kind: Annotated[str | None, Query(include_in_schema=False)] = None,
    limit: Annotated[int | None, Query(include_in_schema=False)] = None,
) -> JobPage:
    found = directory.app_by_registry_id(app)

    if (
        found is None
        or caller.member_of(found[1].organization_id) is None
        or not caller.reaches(found[1], found[0].id)
    ):
        raise HTTPException(404, "app not found")

    wanted = [k.strip() for k in (kinds or kind or "").split(",") if k.strip()]
    live = queue.live_kinds()
    page, per, offset = page_bounds(page, limit or per)

    views = [
        JobQueue.view(j, live)
        for j in queue.for_app(found[0].id, limit=per, kinds=wanted, offset=offset)
    ]
    users = _users(directory, views)

    return JobPage(
        items=[_out(v, users) for v in views],
        total=queue.count_for_app(found[0].id, kinds=wanted),
        page=page,
        per=per,
    )
