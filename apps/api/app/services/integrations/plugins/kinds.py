"""What each bundled plugin provides, read from the entry points it ships, so Connect files a plugin under Cloud or Secrets by what it is, not by its name or its package."""

from __future__ import annotations

from action_platform.core import module
from action_platform.core.secrets import GROUP as SECRET_BACKENDS

GROUPS = {
    "deploy": "action_platform.deploy_target",
    "secrets": SECRET_BACKENDS,
}


def kinds_by_slug() -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}

    for kind, group in GROUPS.items():
        for name, package in module.provider_packages(group).items():
            if not package:
                continue

            found.setdefault(name.replace("/", "-"), []).append(kind)

    return found
