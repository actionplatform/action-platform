"""Change runs: commit an app's pending changes, a deploy overlay's included, automatically or step by step, and read how a run stands."""

from __future__ import annotations

from action_platform.remote.resources.base import Resource, _as
from action_platform.remote.schemas import ChangeRun


class ChangeRunsAPI(Resource):
    def start_change_run(
        self,
        project: str,
        app: str,
        mode: str | None = None,
        overlay: str | None = None,
        release: bool = False,
        scope: str | None = None,
        organization: str | None = None,
    ) -> ChangeRun:
        return _as(
            ChangeRun,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/change-runs",
                {"mode": mode, "overlay": overlay, "release": release, "scope": scope},
                organization,
            ),
        )

    def change_run(
        self,
        project: str,
        app: str,
        run_id: str,
        organization: str | None = None,
    ) -> ChangeRun:
        return _as(
            ChangeRun,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/change-runs/{run_id}",
                None,
                organization,
            ),
        )
