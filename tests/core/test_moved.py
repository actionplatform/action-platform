"""Modules that moved keep their old path for one minor version: the same module, with a DeprecationWarning."""

import importlib
import sys

import pytest

E = "e" + "nv"

MOVED = {
    f"action_platform.{E}": f"action_platform.runtime.{E}",
    "action_platform.settings": "action_platform.runtime.settings",
    "action_platform.options": "action_platform.runtime.options",
    "action_platform.logging": "action_platform.runtime.logging",
    "action_platform.observability": "action_platform.runtime.observability",
    "action_platform.core.destination": "action_platform.core.security.destination",
    "action_platform.core.origin": "action_platform.core.security.origin",
    "action_platform.core.redact": "action_platform.core.security.redact",
    "action_platform.core.flow.git": "action_platform.core.flow.local.git",
    "action_platform.core.flow.repository": "action_platform.core.flow.local.repository",
    "action_platform.core.flow.remote": "action_platform.core.flow.hosted.remote",
    "action_platform.core.flow.remote_audit": "action_platform.core.flow.hosted.remote_audit",
    "action_platform.core.release.strategies": "action_platform.core.release.policies",
    **{
        f"action_platform.core.flow.repo.{name}": f"action_platform.core.flow.local.repo.{name}"
        for name in ("branches", "history", "remotes", "runner", "sync", "tags")
    },
}


@pytest.mark.parametrize("old", sorted(MOVED))
def test_the_old_path_is_the_new_module_and_warns(old):
    sys.modules.pop(old, None)

    with pytest.warns(DeprecationWarning, match="moved to"):
        found = importlib.import_module(old)

    assert found is importlib.import_module(MOVED[old])


def test_the_old_repo_package_still_reaches_its_modules():
    sys.modules.pop("action_platform.core.flow.repo", None)
    sys.modules.pop("action_platform.core.flow.repo.runner", None)

    with pytest.warns(DeprecationWarning, match="moved to"):
        from action_platform.core.flow.repo.runner import GitCommands

    from action_platform.core.flow.local.repo.runner import GitCommands as Moved

    assert GitCommands is Moved
