"""Jobs the platform's worker runs: an import, a readiness check, a deploy started in the background."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.core.exception import ActionPlatformError
from action_platform.mcp import schemas
from action_platform.mcp.annotations import READ_ONLY, tool
from action_platform.remote.client import Remote

OptionalJobId = Annotated[
    str | None,
    Field(
        description="The job id a tool answered with (organizations_import, releases_recheck, deployments_create with background=true)"
    ),
]


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, annotations=READ_ONLY)
    def job_status(
        id: OptionalJobId = None, job_id: OptionalJobId = None
    ) -> schemas.Job:
        """Internal: prefer the resource tools (deployments_status, deployments_logs, releases_readiness). Where a job stands: queued, running, done or failed, with its result or error once it finished. Pass the job as `id` or `job_id`."""
        return remote.job(chosen(id, job_id))

    @tool(mcp, annotations=READ_ONLY)
    def job_logs(
        id: OptionalJobId = None,
        job_id: OptionalJobId = None,
        after: Annotated[
            int,
            Field(
                ge=0,
                description="Lines already read: pass the `next` of the previous answer to get only new ones",
            ),
        ] = 0,
    ) -> schemas.JobLogs:
        """Internal: prefer the resource tools (deployments_logs, deployments_status). What the worker wrote while running a job, from line `after` on. `finished` false means more may come: call again with after=next until it is true. Pass the job as `id` or `job_id`."""
        return remote.job_logs(chosen(id, job_id), after=after)


def chosen(id: str | None, job_id: str | None) -> str:
    if id and job_id and id != job_id:
        raise ActionPlatformError(
            f"id {id!r} and job_id {job_id!r} name different jobs"
        )

    found = id or job_id

    if not found:
        raise ActionPlatformError("name the job: id (or job_id)")

    return found
