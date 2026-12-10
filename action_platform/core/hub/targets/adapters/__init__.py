"""Built-in adapters, registered on import."""

from action_platform.core.hub.targets.adapters.claude import CLAUDE
from action_platform.core.hub.targets.adapters.codex import CODEX
from action_platform.core.hub.targets.registry import ADAPTERS, register

for adapter in (CLAUDE, CODEX):
    if adapter.name not in ADAPTERS:
        register(adapter)

__all__ = ["CLAUDE", "CODEX"]
