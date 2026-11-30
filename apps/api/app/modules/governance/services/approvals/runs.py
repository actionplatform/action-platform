"""An approved request's call, run once, and its `approval.executed` event."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.modules.governance.services.approvals.requests import ApprovalRequests
from app.services.jobs.queue import JobQueue, retried
from app.shared.db import Database


def approved_run(
    database: Database,
    approval: str,
    payload: dict[str, Any],
    run: Callable[[Callable[[dict[str, Any]], None]], Any],
    voids: tuple[type[Exception], ...] = (),
) -> Any:
    """Run an approved request's call once: marked running first, cleared when the worker tries again before the call took effect; `run` reports its outcome through `done` as soon as it took effect, and an error after that leaves it; one of `voids` cancels the request instead of failing its run."""
    approvals = ApprovalRequests(database, JobQueue(database))
    job = payload.get("job_id")
    approvals.ran(approval, {"job": job, "running": True})
    finished: list[bool] = []

    def done(summary: dict[str, Any]) -> None:
        finished.append(True)
        approvals.ran(approval, {"job": job, "ok": True, **summary})
        approvals.executed(approval, True, job)

    try:
        return run(done)
    except Exception as e:
        if not finished and retried(e, payload):
            approvals.ran(approval, None)
        elif not finished:
            approvals.ran(approval, {"job": job, "ok": False, "error": str(e)})

            if not isinstance(e, voids):
                approvals.executed(approval, False, job, str(e))

        raise
