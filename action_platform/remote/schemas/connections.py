"""The organization's plugin connections and the answer of their check."""

from __future__ import annotations

from action_platform.remote.schemas.base import Open, UtcDateTime


class ConnectionResult(Open):
    plugin: str
    status: str | None = None
    detail: str = ""
    facts: dict[str, str] = {}
    checked_at: UtcDateTime | None = None
