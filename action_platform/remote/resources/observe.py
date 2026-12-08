"""The logs, traces and alerts of an app in one scope."""

from __future__ import annotations

from action_platform.remote.resources.base import Resource, _as
from action_platform.remote.schemas import ObserveView


class ObserveAPI(Resource):
    def observe(
        self,
        project: str,
        app: str,
        signal: str,
        scope: str,
        since: int | None = None,
        limit: int | None = None,
        filter: str | None = None,
        after: int | None = None,
        organization: str | None = None,
    ) -> ObserveView:
        return _as(
            ObserveView,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/observe/{signal}",
                None,
                organization,
                scope=scope,
                since=str(since) if since else None,
                limit=str(limit) if limit else None,
                filter=filter,
                after=str(after) if after else None,
            ),
        )
