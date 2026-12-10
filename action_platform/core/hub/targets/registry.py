"""The open registry of target adapters: a new target registers itself, the core never changes."""

from __future__ import annotations

from action_platform.core.exception import ActionPlatformError
from action_platform.core.hub.targets.models import Adapter

ADAPTERS: dict[str, Adapter] = {}


def register(adapter: Adapter) -> Adapter:
    """Add `adapter` under its name; a name already taken is an error."""
    if adapter.name in ADAPTERS:
        raise ActionPlatformError(f"Hub target already registered: {adapter.name!r}")

    ADAPTERS[adapter.name] = adapter

    return adapter


def get(name: str) -> Adapter:
    """The adapter of target `name`; an unknown target is rejected."""
    if name not in ADAPTERS:
        known = ", ".join(sorted(ADAPTERS)) or "none"

        raise ActionPlatformError(f"Unknown hub target: {name!r} (registered: {known})")

    return ADAPTERS[name]


def names() -> list[str]:
    return sorted(ADAPTERS)
