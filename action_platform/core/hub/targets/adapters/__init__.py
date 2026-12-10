"""Built-in adapters, registered on import."""

from action_platform.core.hub.targets.adapters.chatgpt import CHATGPT
from action_platform.core.hub.targets.adapters.claude import CLAUDE
from action_platform.core.hub.targets.adapters.codex import CODEX
from action_platform.core.hub.targets.adapters.copilot import COPILOT
from action_platform.core.hub.targets.adapters.cursor import CURSOR
from action_platform.core.hub.targets.adapters.gemini import GEMINI
from action_platform.core.hub.targets.adapters.qwen import QWEN
from action_platform.core.hub.targets.adapters.windsurf import WINDSURF
from action_platform.core.hub.targets.registry import ADAPTERS, register

for adapter in (CLAUDE, CODEX, CURSOR, GEMINI, CHATGPT, QWEN, COPILOT, WINDSURF):
    if adapter.name not in ADAPTERS:
        register(adapter)

__all__ = [
    "CHATGPT",
    "CLAUDE",
    "CODEX",
    "COPILOT",
    "CURSOR",
    "GEMINI",
    "QWEN",
    "WINDSURF",
]
