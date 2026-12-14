"""Platform events: what changed in an organization, replayed to its event stream; the one import the rest of the API makes."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.modules.events.services import EventsService, watch_changes

LAZY = {
    "EventsService": "app.modules.events.services",
    "watch_changes": "app.modules.events.services",
}

__all__ = ["EventsService", "watch_changes"]


def __getattr__(name: str) -> Any:
    if name not in LAZY:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    value = getattr(import_module(LAZY[name]), name)
    globals()[name] = value

    return value
