"""Live: Action Studio's tasks, routines and machines, stored as a read model, streamed and shown to whoever each project's settings allow; the one import the rest of the API makes."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.modules.live.kinds import LiveJob
    from app.modules.live.services import LivePrune, OfflineSweep

LAZY = {
    "LiveJob": "app.modules.live.kinds",
    "LivePrune": "app.modules.live.services",
    "OfflineSweep": "app.modules.live.services",
}

__all__ = ["LiveJob", "LivePrune", "OfflineSweep"]


def __getattr__(name: str) -> Any:
    if name not in LAZY:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    value = getattr(import_module(LAZY[name]), name)
    globals()[name] = value

    return value
