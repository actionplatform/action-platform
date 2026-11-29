"""A clone made for one operation and removed when it ends: the branch alone, its history and tags without their blobs, for a host the platform cannot write through its API."""

from __future__ import annotations

import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from action_platform.core.flow.local.git import check_ref
from action_platform.core.flow.local.repository import Repository


@contextmanager
def scratch_clone(url: str, branch: str | None = None) -> Iterator[Path]:
    """`url` cloned at `branch` (its default branch when None) into a temporary folder, deleted when the block ends."""
    folder = Path(tempfile.mkdtemp(prefix="ap-scratch-"))
    root = folder / "repo"
    args = ["clone", "--quiet", "--filter=blob:none", "--single-branch"]

    if branch:
        args += ["--branch", check_ref(branch)]

    try:
        Repository(folder).run([*args, "--end-of-options", url, str(root)])

        yield root
    finally:
        shutil.rmtree(folder, ignore_errors=True)
