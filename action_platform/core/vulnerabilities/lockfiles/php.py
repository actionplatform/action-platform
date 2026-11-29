"""composer.lock; composer.json tells which packages are direct."""

from __future__ import annotations

import json
import re
from typing import Any

from action_platform.core.vulnerabilities.packages import PACKAGIST, Package, from_graph

_VERSION = re.compile(r"^v?\d")


def _platform(name: str) -> bool:
    return name == "php" or name.startswith(("ext-", "lib-")) or "/" not in name


def _direct(composer_json: str | None) -> list[str] | None:
    if composer_json is None:
        return None

    data = json.loads(composer_json)
    names = [*(data.get("require") or {}), *(data.get("require-dev") or {})]

    return [n.lower() for n in names if not _platform(n)]


def composer_lock(path: str, text: str, companion: str | None = None) -> list[Package]:
    data: dict[str, Any] = json.loads(text)
    nodes: dict[str, tuple[str, str]] = {}
    edges: dict[str, list[str]] = {}
    dev: dict[str, bool] = {}

    for table in ("packages", "packages-dev"):
        for p in data.get(table) or []:
            name = str(p.get("name") or "").lower()
            version = str(p.get("version") or "")

            if not name or not _VERSION.match(version):
                continue

            nodes[name] = (name, version)
            dev[name] = table == "packages-dev"
            edges[name] = [
                r.lower() for r in p.get("require") or {} if not _platform(r)
            ]

    try:
        roots = _direct(companion)
    except ValueError:
        roots = None

    return from_graph(PACKAGIST, path, nodes, edges, roots, dev)
