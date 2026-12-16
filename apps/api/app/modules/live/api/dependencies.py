"""The live services a route declares, the caller as the visibility function sees them, and the per-process hub and stream slots."""

from typing import Annotated, Any

from fastapi import Depends, Request

from app.api.dependencies.services import get_db
from app.modules.live.services import (
    LiveHub,
    LiveIngest,
    LiveReads,
    LiveSettingsService,
    Slots,
    TableSource,
    Viewer,
)
from app.services.access.caller import Caller
from app.shared.db import DbSession

PUBLISH = "app.flow"


def viewer_of(caller: Caller) -> Viewer:
    return Viewer(
        person_id=caller.user.id,
        roles={
            org.id: role
            for org, role in caller.organizations
            if role is not None and caller.acts_in(org.id)
        },
        teams=caller.teams,
        project_limit=caller.project_id,
    )


def may_publish(caller: Caller, project: Any) -> bool:
    """A project the caller reaches, where their role and the token allow `app.flow`."""
    return caller.reaches(project) and caller.may(project, PUBLISH)[0]


def get_ingest(db: DbSession = Depends(get_db)) -> LiveIngest:
    return LiveIngest(db)


def get_reads(db: DbSession = Depends(get_db)) -> LiveReads:
    return LiveReads(db)


def get_settings(db: DbSession = Depends(get_db)) -> LiveSettingsService:
    return LiveSettingsService(db)


def get_hub(request: Request) -> LiveHub:
    hub = getattr(request.app.state, "live_hub", None)

    if hub is None:
        hub = LiveHub(TableSource(request.app.state.db.session))
        request.app.state.live_hub = hub

    return hub


def get_slots(request: Request) -> Slots:
    slots = getattr(request.app.state, "live_slots", None)

    if slots is None:
        slots = Slots()
        request.app.state.live_slots = slots

    return slots


async def body_size(request: Request) -> int:
    return len(await request.body())


IngestDep = Annotated[LiveIngest, Depends(get_ingest)]
ReadsDep = Annotated[LiveReads, Depends(get_reads)]
SettingsDep = Annotated[LiveSettingsService, Depends(get_settings)]
HubDep = Annotated[LiveHub, Depends(get_hub)]
SlotsDep = Annotated[Slots, Depends(get_slots)]
BodySizeDep = Annotated[int, Depends(body_size)]
