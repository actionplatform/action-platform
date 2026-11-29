"""packages.lock.json: every target framework lists its packages as Direct or Transitive."""

from __future__ import annotations

import json
from typing import Any

from action_platform.core.vulnerabilities.packages import NUGET, Package, from_graph


def packages_lock(path: str, text: str, companion: str | None = None) -> list[Package]:
    data: dict[str, Any] = json.loads(text)
    nodes: dict[str, tuple[str, str]] = {}
    edges: dict[str, list[str]] = {}
    roots: list[str] = []

    for framework, entries in (data.get("dependencies") or {}).items():
        for name, entry in entries.items():
            kind = entry.get("type")
            version = entry.get("resolved")

            if kind == "Project" or not version:
                continue

            key = f"{framework}/{name}"
            nodes[key] = (name, str(version))
            edges[key] = [f"{framework}/{d}" for d in entry.get("dependencies") or {}]

            if kind == "Direct":
                roots.append(key)

    return from_graph(NUGET, path, nodes, edges, roots)
