"""The governance services a route declares, and a call the approval policy holds: the requester it is filed under and the 202 it answers with."""

from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from app.api.dependencies.services import get_db
from app.core.shared import people
from app.modules.governance.schemas.approvals import ApprovalHeld
from app.modules.governance.services.approvals import (
    ApprovalRequests,
    HeldChanges,
    PolicyService,
    Requester,
)
from app.modules.governance.services.freezes import CalendarService, FreezesService
from app.services.access.caller import Caller
from app.services.jobs import JobQueue
from app.shared.db import DbSession

HELD: dict[int | str, dict[str, Any]] = {
    202: {"model": ApprovalHeld, "description": "Held for an approval"}
}


def requester(caller: Caller) -> Requester:
    """The caller as requester; an agent session counts as the person who owns it."""
    return Requester(
        caller.user.id,
        people.label(caller.user),
        caller.client or ("token" if caller.token_id else "web"),
        caller.token_id is not None,
    )


def waiting(approval: str) -> JSONResponse:
    return JSONResponse(
        ApprovalHeld(
            approval=approval, message=f"waiting for approval: {approval}"
        ).model_dump(),
        status_code=202,
    )


def get_approval_requests(request: Request) -> ApprovalRequests:
    if request.app.state.db is None:
        raise HTTPException(503, "no database configured: set AP_DATABASE_URL")

    return ApprovalRequests(request.app.state.db, JobQueue(request.app.state.db))


def get_held_changes(
    request: Request, requests: ApprovalRequests = Depends(get_approval_requests)
) -> HeldChanges:
    return HeldChanges(requests)


def get_approval_policies(db: DbSession = Depends(get_db)) -> PolicyService:
    return PolicyService(db)


def get_freezes(db: DbSession = Depends(get_db)) -> FreezesService:
    return FreezesService(db)


def get_calendar(db: DbSession = Depends(get_db)) -> CalendarService:
    return CalendarService(db)


FreezesDep = Annotated[FreezesService, Depends(get_freezes)]
ApprovalPoliciesDep = Annotated[PolicyService, Depends(get_approval_policies)]
ApprovalRequestsDep = Annotated[ApprovalRequests, Depends(get_approval_requests)]
HeldChangesDep = Annotated[HeldChanges, Depends(get_held_changes)]
CalendarDep = Annotated[CalendarService, Depends(get_calendar)]
