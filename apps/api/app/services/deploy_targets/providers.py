"""The deploy targets plugins provide, loaded once per state of the plugin registry."""

from __future__ import annotations

from threading import Lock

from action_platform.core import module
from action_platform.plugins import registry

_lock = Lock()
_loaded: tuple[registry.Plugins, float, dict[str, type]] | None = None


def provided() -> dict[str, type]:
    """The kinds plugins deploy; reloaded when a plugin was installed or switched, which changes the registry's state."""
    global _loaded

    plugins = registry.installed()

    with _lock:
        if (
            _loaded is None
            or _loaded[0] is not plugins
            or _loaded[1] != plugins.seen_stamp
        ):
            _loaded = (plugins, plugins.seen_stamp, module.load_deploy_targets())

        return dict(_loaded[2])


def reset() -> None:
    global _loaded

    with _lock:
        _loaded = None
