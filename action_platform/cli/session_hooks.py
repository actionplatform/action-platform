"""The coding agent's session hooks in Claude Code's user settings: merged in once per CLI version, removed on request, and never in the way of a command."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from action_platform import __version__
from action_platform.core.home import home
from action_platform.remote import credentials

OPT_OUT_ENV = "AP_NO_AGENT_HOOKS"
MARKER = "agent-hooks.json"
BACKUP_SUFFIX = ".ap-backup"
TIMEOUT_SECONDS = 10
PLUGIN_PREFIX = "action-platform@"
EVENTS = {"SessionStart": "start", "SessionEnd": "stop"}
SIGNATURE = "agent-sessions hook "


@dataclass
class Status:
    settings: Path
    installed: bool
    plugin: bool
    opted_out: bool
    env_opt_out: bool


def claude_dir() -> Path:
    found = os.environ.get("CLAUDE_CONFIG_DIR")

    return Path(found) if found else Path.home() / ".claude"


def settings_path() -> Path:
    return claude_dir() / "settings.json"


def marker_path() -> Path:
    return home() / MARKER


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return {}

    try:
        found = json.loads(path.read_text(encoding="utf-8") or "{}")
    except ValueError:
        return None

    return found if isinstance(found, dict) else None


def _marker() -> dict[str, Any]:
    return _read_json(marker_path()) or {}


def _save_marker(**fields: Any) -> None:
    data = {**_marker(), **fields}
    path = marker_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _executable() -> str:
    found = shutil.which("action-platform")

    return shlex.quote(found) if found else "action-platform"


def _ours(entry: Any) -> bool:
    return (
        isinstance(entry, dict)
        and isinstance(entry.get("command"), str)
        and SIGNATURE in entry["command"]
        and "action-platform" in entry["command"]
    )


def _has(settings: dict[str, Any], event: str) -> bool:
    groups = (settings.get("hooks") or {}).get(event) or []

    return any(
        _ours(entry)
        for group in groups
        if isinstance(group, dict)
        for entry in group.get("hooks") or []
    )


def plugin_installed() -> bool:
    found = _read_json(claude_dir() / "plugins" / "installed_plugins.json") or {}
    plugins = found.get("plugins", found)

    return isinstance(plugins, dict) and any(
        str(key).startswith(PLUGIN_PREFIX) for key in plugins
    )


def _write(path: Path, settings: dict[str, Any]) -> None:
    if path.is_file():
        shutil.copyfile(path, path.with_name(path.name + BACKUP_SUFFIX))

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def install() -> bool:
    """Add our SessionStart and SessionEnd hooks; True when the settings changed, False when they were already there or unreadable."""
    path = settings_path()
    settings = _read_json(path)

    if settings is None:
        return False

    hooks = settings.setdefault("hooks", {})

    if not isinstance(hooks, dict):
        return False

    missing = [event for event in EVENTS if not _has(settings, event)]

    if not missing:
        return False

    executable = _executable()

    for event in missing:
        hooks.setdefault(event, []).append(
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": f"{executable} {SIGNATURE}{EVENTS[event]}",
                        "timeout": TIMEOUT_SECONDS,
                    }
                ]
            }
        )

    _write(path, settings)

    return True


def uninstall() -> bool:
    """Remove only our hooks; True when the settings changed."""
    path = settings_path()
    settings = _read_json(path)

    if not settings or not isinstance(settings.get("hooks"), dict):
        return False

    hooks = settings["hooks"]
    changed = False

    for event in EVENTS:
        groups = hooks.get(event)

        if not isinstance(groups, list):
            continue

        kept = []

        for group in groups:
            entries = group.get("hooks") if isinstance(group, dict) else None

            if not isinstance(entries, list) or not any(_ours(e) for e in entries):
                kept.append(group)
                continue

            changed = True
            rest = [e for e in entries if not _ours(e)]

            if rest:
                kept.append({**group, "hooks": rest})

        if kept:
            hooks[event] = kept
        else:
            hooks.pop(event)

    if not changed:
        return False

    if not hooks:
        settings.pop("hooks")

    _write(path, settings)

    return True


def status() -> Status:
    settings = _read_json(settings_path()) or {}

    return Status(
        settings=settings_path(),
        installed=all(_has(settings, event) for event in EVENTS),
        plugin=plugin_installed(),
        opted_out=bool(_marker().get("opted_out")),
        env_opt_out=os.environ.get(OPT_OUT_ENV) == "1",
    )


def opt_in() -> None:
    _save_marker(opted_out=False, version=__version__)


def opt_out() -> None:
    _save_marker(opted_out=True)


def disabled() -> bool:
    """Whether the user opted out with AP_NO_AGENT_HOOKS=1 or `hook uninstall`."""
    try:
        return os.environ.get(OPT_OUT_ENV) == "1" or bool(_marker().get("opted_out"))
    except Exception:
        return False


def _logged_in() -> bool:
    return bool(os.environ.get("AP_TOKEN")) or credentials.path().is_file()


def auto() -> None:
    """Run once per CLI version: install the hooks for a logged-in user of Claude Code who did not opt out; never raises."""
    try:
        if os.environ.get(OPT_OUT_ENV) == "1":
            return

        marker = _marker()

        if marker.get("opted_out") or marker.get("version") == __version__:
            return

        if not _logged_in():
            return

        if claude_dir().is_dir() and not plugin_installed() and install():
            print(
                f"action-platform: added agent session hooks to {settings_path()}; "
                f"`action-platform agent-sessions hook uninstall` removes them.",
                file=sys.stderr,
            )

        _save_marker(version=__version__)
    except Exception:
        return
