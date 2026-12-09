"""Operations the platform runs in the background, answered as the resource they change and never as a job."""

from __future__ import annotations

from typing import Any

from action_platform.core.exception import ActionPlatformError
from action_platform.mcp import schemas
from action_platform.remote.client import Remote
from action_platform.remote.schemas import Job, JobQueued


def pending(answer: JobQueued, follow: str) -> schemas.Pending:
    """The queued operation without its job: its status, and where to read it."""
    return schemas.Pending(
        status=answer.status or "queued",
        message=answer.message or f"still running on the platform; {follow}",
        approval=answer.approval,
    )


def hide(answer: Any, follow: str) -> Any:
    """The answer, with a queued job turned into `Pending`."""
    if isinstance(answer, JobQueued):
        return pending(answer, follow)

    return answer


def outcome(jobs: list[Job]) -> dict[str, Any]:
    """What the finished operation reported, as one object."""
    result = jobs[0].result if jobs else None

    return result if isinstance(result, dict) else {"result": result}


def followed(
    remote: Remote, ids: list[str], follow: str
) -> list[Job] | schemas.Pending:
    """The jobs once they are done; `Pending` while one still runs after the wait; a failed one raises."""
    jobs = [remote.wait_job(job) for job in ids]

    for job in jobs:
        if job.status == "failed":
            raise ActionPlatformError(job.error or "the operation failed")

    running = [job for job in jobs if job.status != "done"]

    if running:
        return schemas.Pending(
            status=running[0].status,
            message=f"still running on the platform; {follow}",
        )

    return jobs
