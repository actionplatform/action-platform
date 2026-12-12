"""What each bundled plugin provides, read from the entry-point groups its package ships, so Connect files a plugin under Cloud or Secrets by what it is, not by its name."""

from __future__ import annotations

from action_platform.core import module
from action_platform.core.secrets import GROUP as SECRET_BACKENDS

GROUPS = {
    "deploy": "action_platform.deploy_target",
    "secrets": SECRET_BACKENDS,
}


def kinds_by_package() -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}

    for kind, group in GROUPS.items():
        for package in set(module.provider_packages(group).values()) - {""}:
            found.setdefault(package, []).append(kind)

    return found
