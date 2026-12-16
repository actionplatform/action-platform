"""Live: Action Studio's tasks and routines, published as a batch, and the state of the link."""

from __future__ import annotations

from action_platform.remote.resources.base import Resource, _as
from action_platform.remote.schemas import LiveBatchResult, LiveStatus


class LiveAPI(Resource):
    def live_push(self, body: dict, organization: str | None = None) -> LiveBatchResult:
        return _as(
            LiveBatchResult, self._call("POST", "live/events", body, organization)
        )

    def live_status(self, organization: str | None = None) -> LiveStatus:
        return _as(LiveStatus, self._call("GET", "live/status", None, organization))
