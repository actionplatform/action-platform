"""The clones left on the worker's disk by apps it no longer knows: a directory under the workspaces root that no registered app points at and nothing touched for a while is removed."""

from __future__ import annotations

import logging
import shutil
import time
from pathlib import Path

from app.repositories.workspace.registry import Registry

log = logging.getLogger("action_platform.api")

IDLE = 3600.0


def orphaned(registry: Registry, idle: float = IDLE) -> list[Path]:
    """The directories under the workspaces root that no registered app points at and nothing changed for `idle` seconds; a clone an app is being adopted into is younger and stays."""
    root = registry.workspaces

    if not root.is_dir():
        return []

    known = {Path(entry.path).resolve() for entry in registry.list()}
    cutoff = time.time() - idle

    return sorted(
        path
        for path in root.iterdir()
        if path.is_dir()
        and not path.is_symlink()
        and path.resolve() not in known
        and path.stat().st_mtime < cutoff
    )


def remove_orphaned(registry: Registry, idle: float = IDLE) -> list[str]:
    """Remove what `orphaned` finds; the names removed."""
    removed = []

    for path in orphaned(registry, idle):
        shutil.rmtree(path, ignore_errors=True)

        if not path.exists():
            removed.append(path.name)

    if removed:
        log.info("removed %d orphaned workspaces: %s", len(removed), ", ".join(removed))

    return removed
