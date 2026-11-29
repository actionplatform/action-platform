"""AI release notes of a tag: the `release_notes` AI task started and followed, then the body it gives the host release, written only when asked."""

from __future__ import annotations

import time

from action_platform.core.exception import ActionPlatformError
from action_platform.remote.resources.ai import AiAPI
from action_platform.remote.resources.base import (
    JOB_FINISHED,
    JOB_POLL_SECONDS,
    _as,
    _segment,
)
from action_platform.remote.schemas import AiTaskJob, ReleaseNotes

NOTES_WAIT_SECONDS = 300.0


class ReleaseNotesAPI(AiAPI):
    def release_notes(
        self,
        project: str,
        app: str,
        tag: str,
        dry_run: bool = True,
        job: str | None = None,
        organization: str | None = None,
        wait: float = NOTES_WAIT_SECONDS,
    ) -> ReleaseNotes:
        """Notes for `tag` from a new `release_notes` run, or from the run `job` names; the host release body is written only when not `dry_run`. A run still going after `wait` seconds answers its job id and status."""
        if job is None:
            job = self.start_ai_task(
                project, app, "release_notes", {"tag": tag}, organization
            ).job_id

        found = self._notes_job(project, app, job, organization, wait)

        if found.status == "failed":
            raise ActionPlatformError(found.error or f"job {job} failed")

        if found.status != "done" or found.result is None:
            return ReleaseNotes(
                job_id=job, tag=tag, status=found.status, dry_run=dry_run
            )

        written = self._call(
            "POST",
            f"projects/{project}/apps/{app}/releases/{_segment(tag)}/notes",
            {"result_id": found.result.result_id, "dry_run": dry_run},
            organization,
        )

        return _as(
            ReleaseNotes,
            {
                "job_id": job,
                "tag": tag,
                "status": found.status,
                "dry_run": written.get("dry_run", dry_run),
                "body": written.get("body"),
                "url": written.get("url"),
                "provider": found.result.provider,
                "model": found.result.model,
                "reused": found.result.reused,
                "dropped": [d.model_dump() for d in found.result.dropped],
            },
        )

    def _notes_job(
        self,
        project: str,
        app: str,
        job: str,
        organization: str | None,
        wait: float,
    ) -> AiTaskJob:
        deadline = time.monotonic() + wait

        while True:
            found = self.ai_task_job(project, app, job, organization)

            if found.status in JOB_FINISHED or time.monotonic() >= deadline:
                return found

            time.sleep(JOB_POLL_SECONDS)
