"""A package on disk and in transit: a folder read into a mapping of relative path to bytes, the zip archive it travels as, and the safe write of that mapping into a folder."""

from __future__ import annotations

import hashlib
import io
import shutil
import zipfile
from pathlib import Path

from action_platform.core.exception import ActionPlatformError
from action_platform.core.hub.lint.rules.common import unsafe

MAX_BYTES = 5 * 1024 * 1024
SKIPPED_DIRS = {".git", "__pycache__", ".DS_Store"}
SKIPPED_SUFFIXES = (".pyc",)
STAMP = (2020, 1, 1, 0, 0, 0)


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def read(folder: Path) -> dict[str, bytes]:
    """The files under `folder` keyed by their posix path; a symlink or a package over `MAX_BYTES` is refused."""
    root = Path(folder)

    if not root.is_dir():
        raise ActionPlatformError(f"{root} is not a folder")

    files: dict[str, bytes] = {}
    total = 0

    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)

        if SKIPPED_DIRS & set(relative.parts) or path.suffix in SKIPPED_SUFFIXES:
            continue

        if path.is_symlink():
            raise ActionPlatformError(f"{relative.as_posix()} is a symlink: not packed")

        if not path.is_file():
            continue

        total += path.stat().st_size

        if total > MAX_BYTES:
            raise ActionPlatformError(f"the package is larger than {MAX_BYTES} bytes")

        files[relative.as_posix()] = path.read_bytes()

    if not files:
        raise ActionPlatformError(f"{root} has no files to package")

    return files


def pack(files: dict[str, bytes]) -> bytes:
    """The zip archive of `files`; the same files give the same bytes, so the digest is stable."""
    buffer = io.BytesIO()

    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(files):
            entry = zipfile.ZipInfo(path, STAMP)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            bundle.writestr(entry, files[path])

    return buffer.getvalue()


def unpack(archive: bytes, limit: int = MAX_BYTES) -> dict[str, bytes]:
    """The files of `archive`; an unreadable archive, a path escaping the package or more than `limit` bytes unpacked is refused."""
    try:
        bundle = zipfile.ZipFile(io.BytesIO(archive))
    except zipfile.BadZipFile as error:
        raise ActionPlatformError("the package is not a zip archive") from error

    with bundle:
        entries = [entry for entry in bundle.infolist() if not entry.is_dir()]
        bad = sorted(entry.filename for entry in entries if unsafe(entry.filename))

        if bad:
            raise ActionPlatformError(
                f"a file path escapes the package: {', '.join(bad[:5])}"
            )

        if sum(entry.file_size for entry in entries) > limit:
            raise ActionPlatformError(
                f"the package is larger than {limit} bytes once unpacked"
            )

        return {entry.filename: bundle.read(entry) for entry in entries}


def write(files: dict[str, bytes], destination: Path) -> list[Path]:
    """Create `destination` with `files`; the folder must not exist and no path may leave it."""
    root = Path(destination)

    if root.exists():
        raise ActionPlatformError(f"{root} already exists: pass --force to replace it")

    base = root.resolve()
    written = []

    for relative in sorted(files):
        target = (base / relative).resolve()

        if unsafe(relative) or base not in target.parents:
            raise ActionPlatformError(f"{relative} would leave {root}")

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(files[relative])
        written.append(target)

    return written


def install(files: dict[str, bytes], destination: Path, force: bool = False) -> None:
    """Put `files` at `destination` through a sibling staging folder, so a failure leaves nothing half written; `force` replaces what is there."""
    root = Path(destination)

    if root.exists() and not force:
        raise ActionPlatformError(f"{root} already exists: pass --force to replace it")

    staging = root.with_name(f".{root.name}.hub-staging")

    if staging.exists():
        shutil.rmtree(staging)

    try:
        write(files, staging)

        if root.exists():
            shutil.rmtree(root)

        staging.rename(root)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
