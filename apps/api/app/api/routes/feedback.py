"""What an agent reports about the platform from the MCP: filed as an issue on the platform's repository."""

import os

from fastapi import APIRouter

from app.api.dependencies import CallerDep
from app.api.ratelimit import RateLimiter
from app.schemas.feedback import FeedbackRequest, FeedbackResult
from app.services.feedback import FeedbackService, Reported

router = APIRouter(prefix="/api/v1", tags=["feedback"])

LIMITER = RateLimiter(10, 3600)
REPORTED = Reported()


@router.post("/feedback")
def send_feedback(body: FeedbackRequest, caller: CallerDep) -> FeedbackResult:
    """Open an issue on the platform's repository with what the agent hit; the same report twice answers the first issue."""
    service = FeedbackService(os.environ, LIMITER, REPORTED)

    return service.send(caller.user.id, body)
