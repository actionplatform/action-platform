"""A deployment by id or the app's latest, its log and its end, without the job the platform runs behind it."""

from __future__ import annotations

import time
from collections.abc import Callable

from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import ACTIVE, shown
from action_platform.remote.client import Remote
from action_platform.remote.schemas import DeploymentRow, DeploymentStatus, JobLogs

POLL_SECONDS = 3.0


def _stamp(row: DeploymentRow) -> str:
    return row.started_at or row.finished_at or row.synced_at or ""


def find(
    remote: Remote, project: str, app: str, deployment: str | None = None
) -> DeploymentRow:
    """The deployment named `deployment`, or the app's latest when none is named."""
    rows = remote.deployments(project, app).deployments

    if deployment:
        found = next((r for r in rows if r.id == deployment), None)

        if found is None:
            raise ActionPlatformError(
                f"no deployment {deployment!r} for this app: the deployments list shows them"
            )

        return found

    if not rows:
        raise ActionPlatformError("this app has no deployments yet")

    return max(rows, key=_stamp)


def logs(remote: Remote, row: DeploymentRow, after: int = 0) -> JobLogs:
    """What the platform wrote while it ran the deployment, from line `after` on."""
    if not row.job_id:
        raise ActionPlatformError(
            f"deployment {row.id} did not run on the platform: it has no log here"
        )

    return remote.job_logs(row.job_id, after=after)


def finished(row: DeploymentRow) -> bool:
    return row.status not in ACTIVE


def wait(
    remote: Remote,
    project: str,
    app: str,
    deployment: str | None,
    timeout: float,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> DeploymentRow:
    """The deployment once it finished, or as it stands when `timeout` seconds passed."""
    row = find(remote, project, app, deployment)
    deadline = clock() + timeout

    while not finished(row) and clock() < deadline:
        sleep(POLL_SECONDS)
        row = find(remote, project, app, row.id)

    return row


def summary(row: DeploymentRow) -> DeploymentStatus:
    return DeploymentStatus(
        id=row.id,
        target=row.target,
        stage=row.stage,
        version=row.version,
        status=shown(row.status),
        finished=finished(row),
        error=row.error,
    )
