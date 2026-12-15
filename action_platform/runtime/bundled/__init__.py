"""The official templates and plugins index, shipped inside the package so no fetch from their repositories is needed."""

from __future__ import annotations

import hashlib
import json
import shutil
import tarfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parent
TEMPLATES_ARCHIVE = ROOT / "templates.tar.gz"
PLUGINS_INDEX = ROOT / "plugins-index"
STAMP = ".bundled"


def read_json(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None

    return data if isinstance(data, dict) else None


def archive_digest() -> str:
    return hashlib.sha256(TEMPLATES_ARCHIVE.read_bytes()).hexdigest()


def templates_index() -> dict[str, Any] | None:
    """The official templates' index.json, read from the archive without extracting it."""
    with tarfile.open(TEMPLATES_ARCHIVE, "r:gz") as archive:
        member = archive.extractfile("index.json")

        if member is None:
            return None

        data = json.loads(member.read())

    return data if isinstance(data, dict) else None


def extract_templates(dest: Path) -> Path:
    """The official templates unpacked at `dest`, replaced only when the shipped archive changed."""
    digest = archive_digest()
    stamp = dest / STAMP

    if stamp.is_file() and stamp.read_text(encoding="utf-8") == digest:
        return dest

    if dest.exists():
        shutil.rmtree(dest)

    dest.mkdir(parents=True)

    with tarfile.open(TEMPLATES_ARCHIVE, "r:gz") as archive:
        if hasattr(tarfile, "data_filter"):
            archive.extractall(dest, filter="data")
        else:
            archive.extractall(dest)

    stamp.write_text(digest, encoding="utf-8")

    return dest


def plugins_index() -> dict[str, Any] | None:
    return read_json(PLUGINS_INDEX / "index.json")


def plugin(slug: str) -> dict[str, Any] | None:
    if not slug or "/" in slug or slug.startswith("."):
        return None

    return read_json(PLUGINS_INDEX / "plugins" / f"{slug}.json")
