"""The organization's plugin connections: running their check, the brief that makes one pass it, and the plain options of a plugin."""

from __future__ import annotations

from action_platform.core.exception import ActionPlatformError
from action_platform.remote.resources.base import Resource, _as, _segment
from action_platform.remote.schemas import ConnectionResult, PluginOptionsResult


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

    def set_plugin_options(
        self, plugin: str, options: dict[str, str], organization: str | None = None
    ) -> PluginOptionsResult:
        """Write plain options of a plugin over what it holds, leaving the rest and every secret as they are. A secret option is refused before anything is sent: its value never travels through here."""
        row = self._plugin(plugin, organization)
        kinds = {o["key"]: o.get("kind", "text") for o in row.get("options") or []}
        unknown = sorted(set(options) - set(kinds))

        if unknown:
            raise ActionPlatformError(
                f"{plugin} has no option {', '.join(unknown)}: it takes {', '.join(sorted(kinds)) or 'none'}"
            )

        secret = sorted(key for key in options if kinds[key] == "secret")

        if secret:
            raise ActionPlatformError(
                f"{', '.join(secret)} {'is a secret' if len(secret) == 1 else 'are secrets'}: "
                f"no tool takes a secret value. Ask the user to enter it in the web app under "
                f"Plugins > {row.get('name') or plugin} > Configure"
            )

        path = f"plugins/{_segment(plugin)}/options"
        held = self._call("GET", path, None, organization) or {}
        stored = self._call(
            "PUT",
            path,
            {"options": {**(held.get("options") or {}), **options}},
            organization,
        )

        return _as(PluginOptionsResult, {"plugin": plugin, **(stored or {})})

    def _plugin(self, plugin: str, organization: str | None) -> dict:
        found = self._call("GET", "plugins", None, organization) or {}

        for row in found.get("plugins") or []:
            if row.get("slug") == plugin:
                return row

        raise ActionPlatformError(
            f"no plugin {plugin!r} on this platform: its slug is on its Connect card, e.g. aws-lambda or dokploy"
        )
