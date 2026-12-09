"""Platform internals kept for debugging: served only when the server starts with `--admin`."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.mcp import schemas
from action_platform.mcp.annotations import READ_ONLY, tool
from action_platform.remote.client import Remote


def register(mcp: Any) -> None:
    @tool(mcp, annotations=READ_ONLY)
    def job_logs(
        job_id: Annotated[
            str,
            Field(description="A job id the hosted platform answered with"),
        ],
        after: Annotated[
            int,
            Field(
                ge=0,
                description="Lines already read: pass the `next` of the previous answer to get only new ones",
            ),
        ] = 0,
    ) -> schemas.JobLogs:
        """Internal: what the hosted platform's worker wrote while running a job, from line `after` on. Needs `action-platform login`. `finished` false means more may come: call again with after=next."""
        return Remote.from_credentials().job_logs(job_id, after=after)
