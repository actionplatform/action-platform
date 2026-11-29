"""AI tasks: start one on an app, read its job and its proposal."""

from __future__ import annotations

from typing import Any

from action_platform.remote.resources.base import Resource, _as
from action_platform.remote.schemas import AiTaskJob, AiTaskStarted


class AiAPI(Resource):
    def start_ai_task(
        self,
        project: str,
        app: str,
        task: str,
        params: dict[str, Any] | None = None,
        organization: str | None = None,
    ) -> AiTaskStarted:
        return _as(
            AiTaskStarted,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/ai/{task}",
                {"params": params or {}},
                organization,
            ),
        )

    def ai_task_job(
        self, project: str, app: str, job: str, organization: str | None = None
    ) -> AiTaskJob:
        return _as(
            AiTaskJob,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/ai/jobs/{job}",
                None,
                organization,
            ),
        )
