"""Action Platform __init__ module. Importing it defines the version and nothing else: `Config`, `Context` and `ActionPlatform` load on first access, plugins and providers when `bootstrap()` or the first build that needs them composes the package."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any

__version__ = "0.106.0"
__description__ = "Your platform team, as a CLI."

if TYPE_CHECKING:
    from action_platform.core.config import Config
    from action_platform.core.context import Context
    from action_platform.core.facade import ActionPlatform

LAZY = {
    "Config": "action_platform.core.config",
    "Context": "action_platform.core.context",
    "ActionPlatform": "action_platform.core.facade",
}

__all__ = ["Config", "Context", "ActionPlatform"]


def __getattr__(name: str) -> Any:
    if name not in LAZY:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    value = getattr(import_module(LAZY[name]), name)
    globals()[name] = value

    return value
