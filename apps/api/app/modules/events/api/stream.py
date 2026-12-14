"""`GET /api/v1/events/stream`: the organization's events as Server-Sent Events, only those on projects and apps the caller reaches."""

import asyncio
from collections.abc import AsyncIterator
from time import monotonic
from typing import Any

from fastapi import APIRouter, Header, Query, Request
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from app.api.dependencies import CallerDep
from app.modules.events.schemas import EventView
from app.modules.events.services import Cursor, EventsService
from app.services.access.caller import Caller

router = APIRouter(prefix="/api/v1", tags=["management"])

POLL_SECONDS = 1.0
KEEPALIVE_SECONDS = 15.0
OPEN_SECONDS = 600.0
RETRY_MS = 3000


def _organizations(caller: Caller) -> list[str]:
    return [
        org.id
        for org, role in caller.organizations
        if role is not None and caller.acts_in(org.id)
    ]


def _sees(caller: Caller, event: Any, project: Any) -> bool:
    """An event on an app the caller reaches, on a project they reach, or on the organization for its admins with a token not limited to a project or app."""
    if project is None:
        return (
            caller.is_admin(event.organization_id)
            and not caller.project_id
            and not caller.app_id
        )

    if caller.app_id and event.app_id is None:
        return False

    return caller.reaches(project, event.app_id)


def _start(last_event_id: str | None, after: int | None) -> int | None:
    given = (last_event_id or "").strip()

    if given.isdigit():
        return int(given)

    return after


def _frame(event: Any) -> str:
    view = EventView.model_validate(event, from_attributes=True)

    return f"id: {view.id}\nevent: {view.kind}\ndata: {view.model_dump_json()}\n\n"


async def _frames(
    request: Request,
    caller: Caller,
    service: EventsService,
    cursor: Cursor,
    follow: bool,
) -> AsyncIterator[str]:
    organizations = _organizations(caller)
    opened = quiet = monotonic()
    yield f"retry: {RETRY_MS}\n\n"

    while True:
        rows = await run_in_threadpool(service.after, cursor, organizations)

        for event, project in rows:
            if _sees(caller, event, project):
                quiet = monotonic()
                yield _frame(event)

        if not follow or monotonic() - opened > OPEN_SECONDS:
            return

        if await request.is_disconnected():
            return

        if monotonic() - quiet > KEEPALIVE_SECONDS:
            quiet = monotonic()
            yield ": keep-alive\n\n"

        await asyncio.sleep(POLL_SECONDS)


@router.get(
    "/events/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def stream_events(
    request: Request,
    caller: CallerDep,
    last_event_id: str | None = Header(default=None, max_length=20),
    after: int | None = Query(default=None, ge=0),
    follow: bool = True,
) -> StreamingResponse:
    """Server-Sent Events for the organizations, projects and apps the token reaches: `session.created|updated|closed`, and `pull_request`, `ci_run`, `deployment` and `approval` with `.created|.updated`. Each event's `id` resumes the stream as `Last-Event-ID` (or `after`); without one it starts at the newest event. `follow=false` sends what is stored and closes. An open stream closes after ten minutes; reconnect with the last id."""
    service = EventsService(request.app.state.db.session)
    start = _start(last_event_id, after)

    if start is None:
        start = await run_in_threadpool(service.latest, _organizations(caller))

    return StreamingResponse(
        _frames(request, caller, service, Cursor(start), follow),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
