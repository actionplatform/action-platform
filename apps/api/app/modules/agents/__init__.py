"""Agent sessions: the coding agents people run on their own machines, registered per app with what they work on; the one import the rest of the API makes."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.modules.agents.kinds import AgentJob
    from app.modules.agents.services import (
        CLOSED,
        Lens,
        SessionsService,
        SessionSweep,
    )

LAZY = {
    "AgentJob": "app.modules.agents.kinds",
    "CLOSED": "app.modules.agents.services",
    "Lens": "app.modules.agents.services",
    "SessionsService": "app.modules.agents.services",
    "SessionSweep": "app.modules.agents.services",
}

__all__ = ["CLOSED", "AgentJob", "Lens", "SessionSweep", "SessionsService"]


def __getattr__(name: str) -> Any:
    if name not in LAZY:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    value = getattr(import_module(LAZY[name]), name)
    globals()[name] = value

    return value
