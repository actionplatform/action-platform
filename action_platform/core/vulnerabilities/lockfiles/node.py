"""package-lock.json, pnpm-lock.yaml and yarn.lock; package.json tells which dependencies are direct when the lockfile does not."""

from __future__ import annotations

import json
import re
from typing import Any

from action_platform.core.vulnerabilities.packages import (
    NPM,
    Package,
    dev_by_reach,
    from_graph,
)

DEPENDENCY_TABLES = (
    "dependencies",
    "devDependencies",
    "optionalDependencies",
    "peerDependencies",
)
RUNTIME_TABLES = ("dependencies", "optionalDependencies", "peerDependencies")
DEV_TABLE = "devDependencies"
_MODULES = "node_modules/"


def _json(text: str | None) -> dict[str, Any]:
    if not text:
        return {}

    try:
        data = json.loads(text)
    except ValueError:
        return {}

    return data if isinstance(data, dict) else {}


def manifest_ranges(package_json: str | None) -> dict[str, str] | None:
    if package_json is None:
        return None

    data = _json(package_json)
    out: dict[str, str] = {}

    for table in DEPENDENCY_TABLES:
        for name, spec in (data.get(table) or {}).items():
            out.setdefault(name, str(spec))

    return out


def dev_names(package_json: str | None) -> set[str]:
    """The names package.json lists only under devDependencies."""
    data = _json(package_json)
    runtime = {n for t in RUNTIME_TABLES for n in data.get(t) or {}}

    return {n for n in data.get(DEV_TABLE) or {} if n not in runtime}


def _name_at(location: str) -> str:
    return location.rsplit(_MODULES, 1)[-1]


def _resolve(packages: dict[str, Any], location: str, name: str) -> str | None:
    base = location

    while True:
        candidate = f"{base}/{_MODULES}{name}" if base else f"{_MODULES}{name}"

        if candidate in packages:
            return candidate

        if not base:
            return None

        cut = base.rfind("/" + _MODULES)
        base = base[:cut] if cut >= 0 else ""


def _flatten_v1(tree: dict[str, Any], base: str, out: dict[str, Any]) -> None:
    for name, entry in (tree or {}).items():
        if not isinstance(entry, dict):
            continue

        location = f"{base}/{_MODULES}{name}" if base else f"{_MODULES}{name}"
        out[location] = {
            "version": entry.get("version"),
            "dependencies": entry.get("requires") or {},
            "dev": bool(entry.get("dev")),
        }
        _flatten_v1(entry.get("dependencies") or {}, location, out)


def package_lock(
    path: str, text: str, package_json: str | None = None
) -> list[Package]:
    data = _json(text)
    packages: dict[str, Any] = dict(data.get("packages") or {})

    if not packages:
        packages = {"": {}}
        _flatten_v1(data.get("dependencies") or {}, "", packages)
        ranges = manifest_ranges(package_json)
        packages[""] = {"dependencies": ranges} if ranges is not None else {}

    nodes: dict[str, tuple[str, str]] = {}
    edges: dict[str, list[str]] = {}
    dev: dict[str, bool] = {}
    workspaces = [k for k in packages if not k.startswith(_MODULES)]
    roots: list[str] = []

    for location, entry in packages.items():
        if not isinstance(entry, dict) or entry.get("link"):
            continue

        children = [
            found
            for table in DEPENDENCY_TABLES
            for dep in (entry.get(table) or {})
            if (found := _resolve(packages, location, dep)) is not None
        ]

        if location in workspaces:
            roots += children
            continue

        if entry.get("version"):
            nodes[location] = (
                entry.get("name") or _name_at(location),
                str(entry["version"]),
            )
            edges[location] = children
            dev[location] = bool(entry.get("dev"))

    known = bool(packages.get("")) or len(workspaces) > 1

    return from_graph(NPM, path, nodes, edges, roots if known else None, dev)


_PEER = re.compile(r"\(.*$")


def _yaml_tree(text: str) -> dict[str, Any]:
    """The mappings of a YAML file nested by indentation, values as plain strings: enough of YAML for pnpm-lock.yaml."""
    root: dict[str, Any] = {}
    stack: list[tuple[int, dict[str, Any]]] = [(-1, root)]

    for raw in text.splitlines():
        stripped = raw.strip()

        if not stripped or stripped.startswith("#") or stripped.startswith("- "):
            continue

        indent = len(raw) - len(raw.lstrip(" "))
        key, value = _split_key(stripped)

        if key is None:
            continue

        while stack and stack[-1][0] >= indent:
            stack.pop()

        parent = stack[-1][1]

        if value == "":
            child: dict[str, Any] = {}
            parent[key] = child
            stack.append((indent, child))
        else:
            parent[key] = value

    return root


def _split_key(line: str) -> tuple[str | None, str]:
    if line[0] in "'\"":
        quote = line[0]
        end = line.find(quote, 1)

        if end < 0 or line[end + 1 : end + 2] != ":":
            return None, ""

        return line[1:end], line[end + 2 :].strip()

    cut = line.find(": ")

    if cut < 0:
        return (line[:-1], "") if line.endswith(":") else (None, "")

    return line[:cut], line[cut + 2 :].strip().strip("'\"")


def _pnpm_key(key: str) -> tuple[str, str] | None:
    value = _PEER.sub("", key.lstrip("/"))

    if value.startswith("@"):
        scope, _, rest = value.partition("/")
        head = rest.split("@", 1)

        if len(head) == 2:
            return f"{scope}/{head[0]}", head[1].split("_", 1)[0]

        parts = rest.split("/")

        return (f"{scope}/{parts[0]}", parts[1]) if len(parts) >= 2 else None

    if "@" in value:
        name, version = value.split("@", 1)

        return name, version.split("_", 1)[0]

    parts = value.split("/")

    return (parts[0], parts[1].split("_", 1)[0]) if len(parts) >= 2 else None


def _pnpm_version(value: Any) -> str | None:
    if isinstance(value, dict):
        value = value.get("version")

    if not isinstance(value, str) or value.startswith(("link:", "file:", "workspace:")):
        return None

    return _PEER.sub("", value).split("_", 1)[0]


def pnpm_lock(path: str, text: str, package_json: str | None = None) -> list[Package]:
    tree = _yaml_tree(text)
    nodes: dict[str, tuple[str, str]] = {}
    edges: dict[str, list[str]] = {}

    for key in tree.get("packages") or {}:
        parsed = _pnpm_key(key)

        if parsed is not None:
            nodes[f"{parsed[0]}@{parsed[1]}"] = parsed

    graph = tree.get("snapshots") or tree.get("packages") or {}

    for key, entry in graph.items():
        parsed = _pnpm_key(key)

        if parsed is None or not isinstance(entry, dict):
            continue

        edges.setdefault(f"{parsed[0]}@{parsed[1]}", []).extend(
            f"{name}@{version}"
            for table in ("dependencies", "optionalDependencies")
            for name, value in (entry.get(table) or {}).items()
            if (version := _pnpm_version(value)) is not None
        )

    importers = tree.get("importers") or {".": tree}

    def roots_of(tables: tuple[str, ...]) -> list[str]:
        return [
            f"{name}@{version}"
            for importer in importers.values()
            if isinstance(importer, dict)
            for table in tables
            for name, value in (importer.get(table) or {}).items()
            if (version := _pnpm_version(value)) is not None
        ]

    runtime, dev = roots_of(RUNTIME_TABLES), roots_of((DEV_TABLE,))

    return from_graph(
        NPM, path, nodes, edges, runtime + dev, dev_by_reach(edges, runtime, dev)
    )


def _descriptor_name(descriptor: str) -> str:
    cut = descriptor.find("@", 1)

    return descriptor[:cut] if cut > 0 else descriptor


def yarn_lock(path: str, text: str, package_json: str | None = None) -> list[Package]:
    entries: list[tuple[list[str], dict[str, Any]]] = []
    current: dict[str, Any] | None = None
    block: str | None = None

    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue

        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()

        if indent == 0:
            block = None

            if line.startswith("__metadata"):
                current = None
                continue

            descriptors = [
                d.strip().strip('"') for d in line.rstrip(":").split(",") if d.strip()
            ]
            current = {"version": None, "dependencies": {}}
            entries.append((descriptors, current))
            continue

        if current is None:
            continue

        if indent == 2:
            key, _, value = line.partition(" ")
            key = key.rstrip(":")
            block = key if not value else None

            if key == "version":
                current["version"] = value.strip().strip('"')

            continue

        if indent >= 4 and block in ("dependencies", "optionalDependencies"):
            name, _, spec = line.partition(" ")
            current["dependencies"][name.rstrip(":").strip('"')] = spec.strip().strip(
                '"'
            )

    lookup: dict[str, int] = {}

    for index, (descriptors, _) in enumerate(entries):
        for descriptor in descriptors:
            lookup[descriptor] = index

    def find(name: str, spec: str) -> int | None:
        for candidate in (f"{name}@{spec}", f"{name}@npm:{spec}"):
            if candidate in lookup:
                return lookup[candidate]

        return None

    nodes: dict[int, tuple[str, str]] = {}
    edges: dict[int, list[int]] = {}
    roots: list[int] = []
    workspace = False
    only_dev = dev_names(package_json) if package_json is not None else set()
    dev_roots: set[int] = set()

    for index, (descriptors, entry) in enumerate(entries):
        children = [
            found
            for name, spec in entry["dependencies"].items()
            if (found := find(name, spec)) is not None
        ]

        if any("@workspace:" in d for d in descriptors):
            workspace = True
            roots += children

            if any(d.endswith("@workspace:.") for d in descriptors):
                dev_roots |= {
                    found
                    for name, spec in entry["dependencies"].items()
                    if name in only_dev and (found := find(name, spec)) is not None
                }

            continue

        if entry["version"] and descriptors:
            nodes[index] = (_descriptor_name(descriptors[0]), entry["version"])
            edges[index] = children

    ranges = manifest_ranges(package_json)

    if not workspace and ranges is not None:
        roots = [
            found
            for name, spec in ranges.items()
            if (found := find(name, spec)) is not None
        ]
        dev_roots = {
            found
            for name, spec in ranges.items()
            if name in only_dev and (found := find(name, spec)) is not None
        }

    known = workspace or ranges is not None

    if not known:
        return from_graph(NPM, path, nodes, edges, None)

    runtime = [r for r in roots if r not in dev_roots]

    return from_graph(
        NPM, path, nodes, edges, roots, dev_by_reach(edges, runtime, dev_roots)
    )
