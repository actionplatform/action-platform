"""Hub targets: an open registry of adapters that validate, render and place a skill for one AI tool."""

from action_platform.core.hub.targets import adapters
from action_platform.core.hub.targets.engine import (
    TargetsReport,
    declared,
    lint_target,
    lint_targets,
    render,
)
from action_platform.core.hub.targets.models import Adapter, Scope
from action_platform.core.hub.targets.registry import get, names, register
from action_platform.core.hub.targets.variants import resolve

__all__ = [
    "Adapter",
    "Scope",
    "TargetsReport",
    "adapters",
    "declared",
    "get",
    "lint_target",
    "lint_targets",
    "names",
    "register",
    "render",
    "resolve",
]
