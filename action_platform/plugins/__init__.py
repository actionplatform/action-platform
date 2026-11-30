"""Plugins installed next to the CLI: discovery, on/off state, registration on the MCP server and the CLI, lifecycle hooks."""

from action_platform.plugins.environment import (
    base_env,
    hosted,
    machine_env,
    stored_options,
)
from action_platform.plugins.options import Credential, FileOptions, Options
from action_platform.plugins.registry import (
    Loaded,
    PluginError,
    Plugins,
    PluginTools,
    Slots,
    installed,
    reset,
    use_options,
)
from action_platform.plugins.scope import (
    ScopedOptions,
    acting_for,
    current_organization,
)
from action_platform.plugins.state import OFFICIAL_INDEX, Installed, PluginState

__all__ = [
    "Credential",
    "FileOptions",
    "Installed",
    "Loaded",
    "OFFICIAL_INDEX",
    "Options",
    "PluginError",
    "PluginState",
    "PluginTools",
    "Plugins",
    "ScopedOptions",
    "Slots",
    "acting_for",
    "base_env",
    "current_organization",
    "hosted",
    "installed",
    "machine_env",
    "reset",
    "stored_options",
    "use_options",
]
