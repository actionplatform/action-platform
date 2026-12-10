"""Context: the Markdown notes people keep on an app or a project; the one import the rest of the API makes."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.modules.context.services import ContextService, Owner

LAZY = {
    "ContextService": "app.modules.context.services",
    "Owner": "app.modules.context.services",
}

__all__ = ["ContextService", "Owner"]


def __getattr__(name: str) -> Any:
    if name not in LAZY:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    value = getattr(import_module(LAZY[name]), name)
    globals()[name] = value

    return value
