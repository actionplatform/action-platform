"""Cargo.lock; the workspace members (packages with no source) are the roots, so what they depend on is direct."""

from __future__ import annotations

import tomllib

from action_platform.core.vulnerabilities.packages import CRATES, Package, from_graph

_REGISTRY = "registry+"


def _key(name: str, version: str) -> str:
    return f"{name} {version}"


def cargo_lock(path: str, text: str, companion: str | None = None) -> list[Package]:
    rows = [p for p in tomllib.loads(text).get("package") or [] if p.get("name")]
    versions: dict[str, list[str]] = {}

    for p in rows:
        versions.setdefault(p["name"], []).append(str(p.get("version") or ""))

    def resolve(spec: str) -> str | None:
        parts = spec.split()
        name = parts[0]

        if len(parts) > 1:
            return _key(name, parts[1])

        found = versions.get(name) or []

        return _key(name, found[0]) if len(found) == 1 else None

    nodes: dict[str, tuple[str, str]] = {}
    edges: dict[str, list[str]] = {}
    roots: list[str] = []

    for p in rows:
        key = _key(p["name"], str(p.get("version") or ""))
        children = [k for d in p.get("dependencies") or [] if (k := resolve(d))]

        if "source" not in p:
            roots += children
            continue

        if str(p["source"]).startswith(_REGISTRY):
            nodes[key] = (p["name"], str(p.get("version") or ""))
            edges[key] = children

    return from_graph(CRATES, path, nodes, edges, roots or None)
