"""The organization's plugin connections: running their check and the brief that makes one pass it."""

from __future__ import annotations

from action_platform.remote.resources.base import Resource, _as, _segment
from action_platform.remote.schemas import ConnectionResult


class ConnectionsAPI(Resource):
    def connection_fix_prompt(
        self, plugin: str, organization: str | None = None
    ) -> str:
        body = self._call(
            "GET",
            f"connections/deploy/{_segment(plugin)}/prompt",
            None,
            organization,
        )

        return str((body or {}).get("markdown", ""))

    def test_connection(
        self, plugin: str, organization: str | None = None
    ) -> ConnectionResult:
        return _as(
            ConnectionResult,
            self._call(
                "POST",
                f"connections/deploy/{_segment(plugin)}/check",
                None,
                organization,
            ),
        )
