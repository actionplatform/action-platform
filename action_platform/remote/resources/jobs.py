"""Background jobs: queue one, follow it to its end, read its logs."""

from __future__ import annotations

import time
from typing import Any

from action_platform.core.exception import ActionPlatformError
from action_platform.remote.resources.base import (
    JOB_FINISHED,
    JOB_POLL_SECONDS,
    JOB_WAIT_SECONDS,
    Resource,
    _as,
)
from action_platform.remote.schemas import (
    Job,
    JobLogs,
    JobQueued,
)


class JobsAPI(Resource):
    def _queue(self, path: str, body: dict) -> JobQueued:
        return _as(JobQueued, self._call("POST", path, body))

    def wait_job(self, id: str, timeout: float = JOB_WAIT_SECONDS) -> Job:
        """Job `id` once it finished, or as it stands when `timeout` seconds passed; a poll that fails is retried until then."""
        deadline = time.monotonic() + timeout

        while True:
            try:
                job = self.job(id)
            except (ActionPlatformError, OSError) as e:
                if time.monotonic() >= deadline:
                    raise ActionPlatformError(
                        f"job {id} could not be read: {e}; follow it with job_status"
                    ) from e
            else:
                if job.status in JOB_FINISHED or time.monotonic() >= deadline:
                    return job

            time.sleep(JOB_POLL_SECONDS)

    def _followed(self, queued: JobQueued, kind: Any, wait: float) -> Any:
        """The job's result as `kind` when it is done, its error raised when it failed, the queued job while it still runs."""
        job = self.wait_job(queued.job, wait)

        if job.status == "done":
            return _as(kind, job.result)

        if job.status == "failed":
            raise ActionPlatformError(job.error or f"job {job.id} failed")

        return queued.model_copy(update={"status": job.status})

    def job(self, id: str) -> Job:
        return _as(Job, self._call("GET", f"jobs/{id}"))

    def job_logs(self, id: str, after: int = 0, limit: int = 1000) -> JobLogs:
        return _as(
            JobLogs, self._call("GET", f"jobs/{id}/logs", after=after, limit=limit)
        )
