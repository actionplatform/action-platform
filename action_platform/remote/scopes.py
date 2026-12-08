"""One scope of an app, found by its name among the scopes the platform lists."""

from __future__ import annotations

from action_platform.core.exception import ActionPlatformError
from action_platform.remote.schemas import ScopeRow


def find(rows: list[ScopeRow], name: str) -> ScopeRow:
    """The scope called `name`."""
    found = next((r for r in rows if r.name == name), None)

    if found is None:
        raise ActionPlatformError(f"no scope {name!r}: scopes_list shows them")

    return found
