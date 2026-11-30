"""A call the approval policy holds: the requester it is filed under and the 202 it answers with."""

from typing import Any

from fastapi import Depends, Request
from fastapi.responses import JSONResponse

from app.api.dependencies.services import get_approval_requests
from app.core.shared import people
from app.schemas.approvals import ApprovalHeld
from app.services.access.caller import Caller
from app.services.approvals import ApprovalRequests, HeldChanges, Requester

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


def get_held_changes(
    request: Request, requests: ApprovalRequests = Depends(get_approval_requests)
) -> HeldChanges:
    return HeldChanges(requests)
