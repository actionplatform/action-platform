"""The clones older versions kept on the worker's disk, one per app under the workspaces root: nothing reads them any more, so each one nothing touched for a while is removed."""

from __future__ import annotations

import logging
import shutil
import time
from pathlib import Path

log = logging.getLogger("action_platform.api")

IDLE = 3600.0


def old_clones(root: Path, idle: float = IDLE) -> list[Path]:
    """The directories under `root` nothing changed for `idle` seconds; one a worker of an older version still uses during a rolling update is younger and stays."""
    if not root.is_dir():
        return []

    cutoff = time.time() - idle

    return sorted(
        path
        for path in root.iterdir()
        if path.is_dir() and not path.is_symlink() and path.stat().st_mtime < cutoff
    )


def remove_old_clones(root: Path, idle: float = IDLE) -> list[str]:
    """Remove what `old_clones` finds; the names removed."""
    removed = []

    for path in old_clones(root, idle):
        shutil.rmtree(path, ignore_errors=True)

        if not path.exists():
            removed.append(path.name)

    if removed:
        log.info("removed %d old clones: %s", len(removed), ", ".join(removed))

    return removed
