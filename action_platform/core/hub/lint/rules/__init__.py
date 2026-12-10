"""The rule registry: the rules of each kind."""

from action_platform.core.hub.lint.models import Rule
from action_platform.core.hub.lint.rules import asset, plugin, skill

REGISTRY: dict[str, tuple[Rule, ...]] = {
    "skill": skill.RULES,
    "plugin": plugin.RULES,
    "asset": asset.RULES,
}

__all__ = ["REGISTRY"]
