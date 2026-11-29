"""A code host's archive of a ref, unpacked: the files without the folder the host wraps them in."""

from __future__ import annotations

import shutil
import tarfile
import tempfile
from collections.abc import Callable
from pathlib import Path, PurePosixPath


def unpack(archive: Path, dest: Path) -> None:
    """Extract the tar (gzip or not) `archive` into `dest`, dropping its single top folder; members that would land outside `dest`, devices and links that leave the tree are skipped."""
    dest.mkdir(parents=True, exist_ok=True)

    with tarfile.open(archive, "r:*") as tar:
        members = [m for m in (_stripped(m) for m in tar.getmembers()) if m]

        if hasattr(tarfile, "data_filter"):
            tar.extractall(dest, members=members, filter=_keep)
        else:
            tar.extractall(
                dest, members=[m for m in members if m.isfile() or m.isdir()]
            )


def fetch(download: Callable[[Path], None], dest: Path) -> None:
    """Unpack what `download` writes to a temporary file into `dest`, then remove the file."""
    folder = Path(tempfile.mkdtemp(prefix="ap-archive-"))

    try:
        file = folder / "archive.tar.gz"
        download(file)
        unpack(file, dest)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _stripped(member: tarfile.TarInfo) -> tarfile.TarInfo | None:
    parts = PurePosixPath(member.name).parts[1:]

    if not parts or member.name.startswith("/") or ".." in parts:
        return None

    member.name = "/".join(parts)

    return member


def _keep(member: tarfile.TarInfo, path: str) -> tarfile.TarInfo | None:
    try:
        return tarfile.data_filter(member, path)
    except tarfile.FilterError:
        return None
