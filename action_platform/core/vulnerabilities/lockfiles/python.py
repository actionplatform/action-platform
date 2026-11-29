"""poetry.lock, uv.lock and pinned requirements files; pyproject.toml tells which dependencies are direct."""

from __future__ import annotations

import re
from typing import Any

import tomllib

from action_platform.core.vulnerabilities.packages import (
    PYPI,
    Package,
    dev_by_reach,
    from_graph,
    osv_name,
)

_REQUIREMENT = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
_DEV_FILE = re.compile(r"(?:^|[-_.])(?:dev|test|tests)(?:[-_.]|$)")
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


def declared(pyproject: str | None) -> tuple[set[str], set[str]] | None:
    """The runtime dependencies pyproject.toml declares (extras included) and the ones only its development groups do; None without the file."""
    if pyproject is None:
        return None

    data = _toml(pyproject)
    project = data.get("project") or {}
    runtime_specs: list[str] = list(project.get("dependencies") or [])

    for extra in (project.get("optional-dependencies") or {}).values():
        runtime_specs += list(extra or [])

    dev_specs: list[str] = []

    for group in (data.get("dependency-groups") or {}).values():
        dev_specs += [s for s in group or [] if isinstance(s, str)]

    def names(specs: list[str]) -> set[str]:
        return {_name(m.group(1)) for s in specs if (m := _REQUIREMENT.match(s))}

    poetry = (data.get("tool") or {}).get("poetry") or {}
    dev_tables = [poetry.get("dev-dependencies") or {}]
    dev_tables += [
        (g or {}).get("dependencies") or {}
        for n, g in (poetry.get("group") or {}).items()
        if n != "main"
    ]
    main = dict(poetry.get("dependencies") or {})
    main |= ((poetry.get("group") or {}).get("main") or {}).get("dependencies") or {}
    runtime = names(runtime_specs) | {_name(n) for n in main if n.lower() != "python"}
    dev = names(dev_specs) | {
        _name(n) for t in dev_tables for n in t if n.lower() != "python"
    }

    return runtime, dev - runtime


def direct_names(pyproject: str | None) -> set[str] | None:
    """The dependencies pyproject.toml declares, every group and extra included; None without the file."""
    found = declared(pyproject)

    return None if found is None else found[0] | found[1]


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
    found = declared(pyproject)
    dev = _poetry_dev(rows)

    if not dev and found is not None:
        dev = dev_by_reach(edges, found[0], found[1])

    return from_graph(
        PYPI,
        path,
        nodes,
        edges,
        None if found is None else found[0] | found[1],
        dev,
    )


def _poetry_dev(rows: list[dict[str, Any]]) -> dict[str, bool]:
    """What the lockfile itself says: `groups` (Poetry 2) or `category` (Poetry 1)."""
    out: dict[str, bool] = {}

    for p in rows:
        if not p.get("name"):
            continue

        if isinstance(p.get("groups"), list):
            out[_name(p["name"])] = "main" not in p["groups"]
        elif p.get("category") in ("main", "dev"):
            out[_name(p["name"])] = p["category"] == "dev"

    return out


def uv_lock(path: str, text: str, pyproject: str | None = None) -> list[Package]:
    rows = _toml(text).get("package") or []
    nodes: dict[str, tuple[str, str]] = {}
    edges: dict[str, list[str]] = {}
    runtime: list[str] = []
    dev: list[str] = []

    for p in rows:
        name = p.get("name")

        if not name:
            continue

        source = p.get("source") or {}
        deps = list(p.get("dependencies") or [])

        for group in (p.get("optional-dependencies") or {}).values():
            deps += list(group or [])

        dev_deps = [
            d
            for group in (p.get("dev-dependencies") or {}).values()
            for d in group or []
        ]
        children = [_name(d["name"]) for d in deps if d.get("name")]
        dev_children = [_name(d["name"]) for d in dev_deps if d.get("name")]

        if "registry" not in source:
            if source.get("editable") == "." or source.get("virtual") == ".":
                runtime += children
                dev += dev_children

            continue

        nodes[_name(name)] = (name, str(p.get("version") or ""))
        edges[_name(name)] = children + dev_children

    if not runtime and not dev:
        found = declared(pyproject)

        if found is not None:
            runtime, dev = list(found[0]), list(found[1])

    roots = runtime + dev

    return from_graph(
        PYPI,
        path,
        nodes,
        edges,
        roots or None,
        dev_by_reach(edges, runtime, dev) if roots else None,
    )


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

    stem = path.rsplit("/", 1)[-1].removeprefix("requirements").removesuffix(".txt")
    dev = dict.fromkeys(nodes, True) if _DEV_FILE.search(stem) else None

    if not noted:
        return from_graph(PYPI, path, nodes, {}, list(nodes), dev)

    edges: dict[str, list[str]] = {}

    for child, owners in parents.items():
        for owner in owners:
            edges.setdefault(owner, []).append(child)

    roots = [n for n in nodes if n not in noted or n in from_file]

    return from_graph(PYPI, path, nodes, edges, roots, dev)
