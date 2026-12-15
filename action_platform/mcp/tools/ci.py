"""`pipelines_*` tools: read-only looks at the runs, logs and queue of the CI server this machine is set up for, through the CIRunner contract; the `ci_*` names keep their `kind` for one more minor."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.abc.ci_runner import LOG_WINDOW
from action_platform.core.operations import operation
from action_platform.mcp import params
from action_platform.mcp.annotations import READ_ONLY, legacy_tool, tool
from action_platform.plugins import ci

Kind = Annotated[
    str,
    Field(
        description="The CI server, as its plugin registers it; empty for the only one installed"
    ),
]
Job = Annotated[
    str, Field(description="The job as the CI names it, e.g. team/app/main")
]
Pipeline = Annotated[
    str, Field(description="The pipeline as the CI names it, e.g. team/app/main")
]
Limit = Annotated[int, Field(description="How many, newest first", ge=1, le=100)]
Number = Annotated[int, Field(description="Run number; 0 for the latest")]
Start = Annotated[
    int,
    Field(description="Offset to read from; next_start of the last read", ge=0),
]
Node = Annotated[
    str,
    Field(
        description="One stage or step, by the id its stages give; empty for the whole console"
    ),
]
Tail = Annotated[
    bool,
    Field(description="Read the end of the log instead of a window from `start`"),
]
Window = Annotated[
    int,
    Field(description="At most this many bytes per read", ge=1024, le=LOG_WINDOW),
]


def register(mcp: Any) -> None:
    @tool(mcp, operation("pipelines", "runs"), aliases=(), annotations=READ_ONLY)
    def pipelines_runs(
        pipeline: Pipeline, limit: params.Limit = 20
    ) -> list[dict[str, Any]]:
        """The latest runs of a pipeline: number, status, branch, commit, what started it, when and how long. The CI server is the one this machine is set up for."""
        return ci.runs(ci.automatic(), pipeline, limit)

    @tool(mcp, operation("pipelines", "get"), aliases=(), annotations=READ_ONLY)
    def pipelines_get(
        pipeline: Pipeline, number: params.RunNumber = None
    ) -> dict[str, Any]:
        """One run: status, timing, its parameters (secrets masked), what started it and the commits it built. The CI server is the one this machine is set up for."""
        return ci.run(ci.automatic(), pipeline, number or 0)

    @tool(mcp, operation("pipelines", "logs"), aliases=(), annotations=READ_ONLY)
    def pipelines_logs(
        pipeline: Pipeline,
        number: Annotated[int, Field(description="Run number")],
        start: params.LogStart = 0,
        node: params.LogNode = None,
        limit: params.LogLimit = None,
        tail: params.LogTail = False,
    ) -> dict[str, Any]:
        """A window of a run's log from an offset, secrets masked: `text`, `next_start` to resume from and `more` while there is more to read or the run still writes. The CI server is the one this machine is set up for."""
        return ci.log(ci.automatic(), pipeline, number, start, node, limit, tail)

    @tool(mcp, operation("pipelines", "queue"), aliases=(), annotations=READ_ONLY)
    def pipelines_queue() -> list[dict[str, Any]]:
        """What waits in the CI server's queue, since when and why. The CI server is the one this machine is set up for."""
        return ci.queue(ci.automatic())

    @legacy_tool(mcp, "ci_runs", "pipelines_runs", annotations=READ_ONLY)
    def ci_runs(job: Job, limit: Limit = 20, kind: Kind = "") -> list[dict[str, Any]]:
        """The latest runs of a job: number, status, branch, commit, what started it, when and how long."""
        return ci.runs(ci.runner(kind), job, limit)

    @legacy_tool(mcp, "ci_run", "pipelines_get", annotations=READ_ONLY)
    def ci_run(job: Job, number: Number = 0, kind: Kind = "") -> dict[str, Any]:
        """One run: status, timing, its parameters (secrets masked), what started it and the commits it built."""
        return ci.run(ci.runner(kind), job, number)

    @legacy_tool(mcp, "ci_log", "pipelines_logs", annotations=READ_ONLY)
    def ci_log(
        job: Job,
        number: Annotated[int, Field(description="Run number")],
        start: Start = 0,
        node: Node = "",
        limit: Window = 64 * 1024,
        kind: Kind = "",
        tail: Tail = False,
    ) -> dict[str, Any]:
        """A window of a run's log from an offset, secrets masked: `text`, `next_start` to resume from and `more` while there is more to read or the run still writes."""
        return ci.log(ci.runner(kind), job, number, start, node, limit, tail)

    @legacy_tool(mcp, "ci_queue", "pipelines_queue", annotations=READ_ONLY)
    def ci_queue(kind: Kind = "") -> list[dict[str, Any]]:
        """What waits in the CI server's queue, since when and why."""
        return ci.queue(ci.runner(kind))
