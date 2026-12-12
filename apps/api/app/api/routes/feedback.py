"""What an agent reports about the platform from the MCP: filed as an issue on the platform's repository."""

import os

from fastapi import APIRouter, Request

from app.api.dependencies import CallerDep, DbDep
from app.api.ratelimit import RateLimiter
from app.schemas.feedback import FeedbackRequest, FeedbackResult
from app.services.feedback import FeedbackService, Reported, TrackerToken

router = APIRouter(prefix="/api/v1", tags=["feedback"])

LIMITER = RateLimiter("feedback", 10, 3600)
REPORTED = Reported()


@router.post("/feedback")
def send_feedback(
    body: FeedbackRequest, caller: CallerDep, db: DbDep, request: Request
) -> FeedbackResult:
    """Open an issue on the platform's repository with what the agent hit; the same report twice answers the first issue."""
    tracker = TrackerToken(db, request.app.state.sealer)
    service = FeedbackService(os.environ, LIMITER, REPORTED, tracker)

    return service.send(caller.user.id, body)
