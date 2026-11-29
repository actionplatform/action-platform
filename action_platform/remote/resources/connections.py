"""The organization's plugin connections: the brief that makes one pass its check."""

from __future__ import annotations

from action_platform.remote.resources.base import Resource, _segment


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
