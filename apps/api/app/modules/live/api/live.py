"""Live: what Action Studio publishes through the CLI, and what the web reads and follows.

`POST /live/events` takes a `write` token and, per event, `app.flow` on the project the event's repository belongs to. The reads answer for any role: what each row shows is decided by the project's live settings, and a project the caller may not see looks absent."""

from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from app.api.dependencies import CallerDep, OrgDep
from app.api.ratelimit import RateLimiter
from app.core.errors import Forbidden
from app.modules.live.api.dependencies import (
    PUBLISH,
    BodySizeDep,
    HubDep,
    IngestDep,
    ReadsDep,
    SlotsDep,
    may_publish,
    viewer_of,
)
from app.modules.live.schemas import (
    Batch,
    BatchResult,
    LiveStatus,
    LogPage,
    Machines,
    Routines,
    Runs,
    TaskDetail,
    TaskFilter,
    TaskPage,
)
from app.modules.live.services import (
    LiveStream,
    Publisher,
    Watch,
    check_bytes,
)
from app.services.access.caller import Caller

router = APIRouter(prefix="/api/v1", tags=["live"])

PUBLISHES = RateLimiter("live_events", limit=120, window=60.0)
TaskStatus = Literal["running", "done", "failed", "cancelled"]
TaskSourceKind = Literal["manual", "routine"]


def _caller_key(caller: Caller) -> str:
    return caller.token_id or f"user:{caller.user.id}"


def _throttle(caller: Caller) -> None:
    if PUBLISHES.allow(_caller_key(caller)):
        return

    wait = max(1, int(PUBLISHES.retry_after()))

    raise HTTPException(
        429,
        {
            "code": "rate_limited",
            "detail": "too many live batches from this token",
            "retry_after": wait,
        },
        headers={"Retry-After": str(wait)},
    )


@router.post(
    "/live/events",
    responses={
        413: {"description": "More than 500 events or 256 KB"},
        429: {"description": "Too many batches from this token"},
    },
)
def publish_live_events(
    body: Batch,
    size: BodySizeDep,
    org: OrgDep,
    caller: CallerDep,
    ingest: IngestDep,
) -> BatchResult:
    """Apply a batch from one machine: events above the machine's last `seq` in order, one transaction; a duplicate changes nothing and an event the caller may not publish is answered in `rejected`."""
    check_bytes(size)
    ok, why = caller.allows(None, PUBLISH)

    if not ok:
        raise Forbidden(why)

    _throttle(caller)
    publisher = Publisher(caller.user.id, lambda project: may_publish(caller, project))

    return ingest.apply(org.id, publisher, body)


@router.get("/live/status")
def live_status(org: OrgDep, caller: CallerDep, reads: ReadsDep) -> LiveStatus:
    """Whether the caller may publish from Action Studio, and which of the projects they reach share their live activity."""
    return reads.status(
        org.id,
        caller.reaches,
        lambda project: may_publish(caller, project),
    )


@router.get("/live/tasks")
def list_live_tasks(
    org: OrgDep,
    caller: CallerDep,
    reads: ReadsDep,
    project_id: str | None = Query(default=None, max_length=64),
    status: TaskStatus | None = None,
    source: TaskSourceKind | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    cursor: str | None = Query(default=None, max_length=200),
) -> TaskPage:
    """Tasks the caller may see, newest first."""
    return reads.tasks(
        org.id,
        viewer_of(caller),
        TaskFilter(project_id, status, source),
        cursor,
        limit,
    )


@router.get("/live/tasks/{key}")
def get_live_task(
    key: str, org: OrgDep, caller: CallerDep, reads: ReadsDep
) -> TaskDetail:
    """One task with its stages; 404 when it does not exist for the caller."""
    return reads.task(org.id, viewer_of(caller), key)


@router.get("/live/tasks/{key}/logs")
def get_live_task_logs(
    key: str,
    org: OrgDep,
    caller: CallerDep,
    reads: ReadsDep,
    after: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=1000),
) -> LogPage:
    """The task's lines after line `after`; none, with `detail: status_only`, when the project shares only the status with the caller."""
    return reads.logs(org.id, viewer_of(caller), key, after, limit)


@router.get("/live/routines")
def list_live_routines(
    org: OrgDep,
    caller: CallerDep,
    reads: ReadsDep,
    project_id: str | None = Query(default=None, max_length=64),
) -> Routines:
    return reads.routines(org.id, viewer_of(caller), project_id)


@router.get("/live/routines/{key}/runs")
def list_live_routine_runs(
    key: str,
    org: OrgDep,
    caller: CallerDep,
    reads: ReadsDep,
    limit: int = Query(default=20, ge=1, le=100),
) -> Runs:
    """The routine's latest runs, newest first."""
    return reads.runs(org.id, viewer_of(caller), key, limit)


@router.get("/live/machines")
def list_live_machines(org: OrgDep, caller: CallerDep, reads: ReadsDep) -> Machines:
    """The machines the caller may see: their own, and those publishing into projects whose activity they see."""
    return reads.machines(org.id, viewer_of(caller))


def _start(last_event_id: str | None) -> int | None:
    given = (last_event_id or "").strip()

    return int(given) if given.isdigit() else None


@router.get(
    "/live/stream",
    response_class=StreamingResponse,
    responses={
        200: {"content": {"text/event-stream": {}}},
        429: {"description": "Too many open streams"},
    },
)
async def stream_live(
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    hub: HubDep,
    slots: SlotsDep,
    project_id: list[str] | None = Query(default=None),
    last_event_id: str | None = Header(default=None, max_length=20),
    follow: bool = True,
) -> StreamingResponse:
    """Server-sent events: the types of `POST /live/events`, plus `machine.online`, `machine.offline`, `settings.changed` and `reset`. Each `id` resumes the stream as `Last-Event-ID`, up to 1000 events or ten minutes back; past that the stream sends `reset` and ends. A stream limited to `project_id` ends when those projects stop sharing. `follow=false` sends the replay and ends."""
    key = _caller_key(caller)
    slots.take(key, org.id)
    watch = Watch(viewer_of(caller), org.id, set(project_id) if project_id else None)
    stream = LiveStream(request.app.state.db.session, hub)

    try:
        start = await stream.start(watch, _start(last_event_id))
    except BaseException:
        slots.give(key, org.id)
        raise

    async def frames():
        try:
            async for text in stream.frames(
                watch, start, follow, request.is_disconnected
            ):
                yield text
        finally:
            slots.give(key, org.id)

    return StreamingResponse(
        frames(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )
