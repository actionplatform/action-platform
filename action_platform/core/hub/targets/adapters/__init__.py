"""Built-in adapters, registered on import."""

from action_platform.core.hub.targets.adapters.claude import CLAUDE
from action_platform.core.hub.targets.registry import ADAPTERS, register

if CLAUDE.name not in ADAPTERS:
    register(CLAUDE)

__all__ = ["CLAUDE"]
