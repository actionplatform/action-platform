"""Fix with AI: start the organization's model on an app, and read how a run stands."""

from __future__ import annotations

from action_platform.remote.resources.base import Resource, _as
from action_platform.remote.schemas import AiFixQueued, AiFixRun


class AiFixAPI(Resource):
    def fix_with_ai(
        self,
        project: str,
        app: str,
        kind: str,
        run: int | None = None,
        job: str = "",
        pull_request: int | None = None,
        organization: str | None = None,
    ) -> AiFixQueued:
        return _as(
            AiFixQueued,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/ai-fix",
                {"kind": kind, "run": run, "job": job, "pull_request": pull_request},
                organization,
            ),
        )

    def ai_fix_run(
        self,
        project: str,
        app: str,
        job_id: str,
        organization: str | None = None,
    ) -> AiFixRun:
        return _as(
            AiFixRun,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/ai-fix/{job_id}",
                None,
                organization,
            ),
        )
