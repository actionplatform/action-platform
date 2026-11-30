"""What a whole-configuration write changes on the scopes of criticality medium or above."""

from __future__ import annotations

from typing import Any

from action_platform.core.exception import ConfigError
from action_platform.core.targets import TargetSpec, parse_targets


def guarded_changes(
    guarded: list[str], before: dict, after: dict, runtime: bool = True
) -> list[str]:
    """The scopes of `guarded` whose deploy changes from configuration `before` to `after`: a target that serves one is added, removed or edited, or, with `runtime`, `[project] runtime` changes while a target serves one."""
    if not guarded:
        return []

    old, new = _targets(before), _targets(after)

    if old is None or new is None:
        changed = before.get("deploy") != after.get("deploy")

        moved = runtime and _runtime(before) != _runtime(after)

        return list(guarded) if changed or moved else []

    edited = [
        spec
        for name in {*old, *new}
        if old.get(name) != new.get(name)
        for spec in (old.get(name), new.get(name))
        if spec is not None
    ]

    if runtime and _runtime(before) != _runtime(after):
        edited += [*old.values(), *new.values()]

    return [s for s in guarded if any(spec.serves(s) for spec in edited)]


def _targets(config: dict) -> dict[str, TargetSpec] | None:
    deploy = config.get("deploy") or {}

    if not isinstance(deploy, dict):
        return None

    try:
        return {spec.name: spec for spec in parse_targets(deploy)}
    except (ConfigError, TypeError, ValueError):
        return None


def _runtime(config: dict) -> Any:
    project = config.get("project")

    return project.get("runtime") if isinstance(project, dict) else None
