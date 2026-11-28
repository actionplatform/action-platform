"""poetry.lock, uv.lock and pinned requirements files; pyproject.toml tells which dependencies are direct."""

from __future__ import annotations

import re
from typing import Any

import tomllib

from action_platform.core.vulnerabilities.packages import (
    PYPI,
    Package,
    from_graph,
    osv_name,
)

_REQUIREMENT = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
_PINNED = re.compile(
    r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*===?\s*([^\s;\\#,]+)"
)


def _name(value: str) -> str:
    return osv_name(PYPI, value)


def _toml(text: str) -> dict[str, Any]:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return {}


def direct_names(pyproject: str | None) -> set[str] | None:
    """The dependencies pyproject.toml declares, every group and extra included; None without the file."""
    if pyproject is None:
        return None

    data = _toml(pyproject)
    project = data.get("project") or {}
    specs: list[str] = list(project.get("dependencies") or [])

    for extra in (project.get("optional-dependencies") or {}).values():
        specs += list(extra or [])

    for group in (data.get("dependency-groups") or {}).values():
        specs += [s for s in group or [] if isinstance(s, str)]

    names = {_name(m.group(1)) for s in specs if (m := _REQUIREMENT.match(s))}
    poetry = (data.get("tool") or {}).get("poetry") or {}
    tables = [poetry.get("dependencies") or {}, poetry.get("dev-dependencies") or {}]
    tables += [
        (g or {}).get("dependencies") or {}
        for g in (poetry.get("group") or {}).values()
    ]
    names |= {_name(n) for t in tables for n in t if n.lower() != "python"}

    return names


def poetry_lock(path: str, text: str, pyproject: str | None = None) -> list[Package]:
    rows = _toml(text).get("package") or []
    nodes = {
        _name(p["name"]): (p["name"], str(p["version"]))
        for p in rows
        if p.get("name") and p.get("version")
    }
    edges = {
        _name(p["name"]): [_name(d) for d in (p.get("dependencies") or {})]
        for p in rows
        if p.get("name")
    }

    return from_graph(PYPI, path, nodes, edges, direct_names(pyproject))


def uv_lock(path: str, text: str, pyproject: str | None = None) -> list[Package]:
    rows = _toml(text).get("package") or []
    nodes: dict[str, tuple[str, str]] = {}
    edges: dict[str, list[str]] = {}
    roots: list[str] = []

    for p in rows:
        name = p.get("name")

        if not name:
            continue

        source = p.get("source") or {}
        deps = list(p.get("dependencies") or [])

        for table in ("optional-dependencies", "dev-dependencies"):
            for group in (p.get(table) or {}).values():
                deps += list(group or [])

        children = [_name(d["name"]) for d in deps if d.get("name")]

        if "registry" not in source:
            if source.get("editable") == "." or source.get("virtual") == ".":
                roots += children

            continue

        nodes[_name(name)] = (name, str(p.get("version") or ""))
        edges[_name(name)] = children

    if not roots:
        found = direct_names(pyproject)
        roots = list(found) if found is not None else []

    return from_graph(PYPI, path, nodes, edges, roots or None)


def requirements(path: str, text: str, pyproject: str | None = None) -> list[Package]:
    """Pinned lines (`name==version`); with pip-compile's `# via` notes, which ones are direct and what pulls the rest in."""
    nodes: dict[str, tuple[str, str]] = {}
    parents: dict[str, set[str]] = {}
    noted: set[str] = set()
    from_file: set[str] = set()
    current: str | None = None
    via = False

    for raw in text.splitlines():
        line = raw.rstrip()
        comment = line.strip()

        if comment.startswith("#"):
            note = comment.lstrip("#").strip()

            if current is None:
                continue

            if note.startswith("via"):
                via = True
                noted.add(current)
                note = note[3:].strip()
            elif not via or not raw.startswith((" ", "\t")):
                via = False
                continue

            if note.startswith("-r") or note.startswith("-c"):
                from_file.add(current)
            elif note and (m := _REQUIREMENT.match(note)):
                parents.setdefault(current, set()).add(_name(m.group(1)))

            continue

        via = False

        if not comment or comment.startswith("-"):
            current = None if not raw.startswith((" ", "\t")) else current
            continue

        pinned = _PINNED.match(line)

        if pinned is None:
            current = None
            continue

        current = _name(pinned.group(1))
        nodes[current] = (pinned.group(1), pinned.group(2))

    if not noted:
        return from_graph(PYPI, path, nodes, {}, list(nodes))

    edges: dict[str, list[str]] = {}

    for child, owners in parents.items():
        for owner in owners:
            edges.setdefault(owner, []).append(child)

    roots = [n for n in nodes if n not in noted or n in from_file]

    return from_graph(PYPI, path, nodes, edges, roots)
