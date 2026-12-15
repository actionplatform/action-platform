"""The organization's plugin connections and the answer of their check."""

from __future__ import annotations

from typing import Any

from action_platform.remote.schemas.base import Open, UtcDateTime


class ConnectionResult(Open):
    plugin: str
    status: str | None = None
    detail: str = ""
    facts: dict[str, str] = {}
    checked_at: UtcDateTime | None = None


class PluginOptionsResult(Open):
    """What a plugin's options hold after a change: the plain values, and the names of the secrets kept, never their values."""

    plugin: str
    options: dict[str, Any] = {}
    secrets: list[str] = []
