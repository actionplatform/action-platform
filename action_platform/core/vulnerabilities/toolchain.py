"""The runtimes and package managers a repository's CI installs: `packageManager` and `engines` of package.json, `.nvmrc`, `.node-version`, `.tool-versions`, `.python-version` and the GitHub Actions workflows that set them up."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

WORKFLOWS = ".github/workflows"
MAX_WORKFLOWS = 12
VERSION_FILES = {
    ".nvmrc": "node",
    ".node-version": "node",
    ".python-version": "python",
}
TOOL_VERSIONS = {"nodejs": "node", "node": "node", "python": "python"}
MANAGERS = ("npm", "pnpm", "yarn", "poetry", "uv")
NODE_NPM = {16: "8", 18: "10", 20: "10", 22: "10", 24: "11"}

_KEY = re.compile(r"^(\s*)(-\s+)?([\w.-]+):\s*(.*?)\s*$")
_MATRIX = re.compile(r"^\$\{\{\s*matrix\.([\w-]+)\s*\}\}$")
_GLOBAL_NPM = re.compile(r"\bnpm\s+(?:install|i)\s+(?:-g|--global)\s+npm@([\w.\-]+)")
_COREPACK = re.compile(
    r"\bcorepack\s+(?:prepare|use|install\s+-g)\s+(pnpm|yarn)@([\w.\-]+)"
)
_PIP_TOOL = re.compile(r"\b(poetry|uv)\s*(?:==|@)\s*([\d][\w.\-]*)")
_SETUP = {
    "actions/setup-node": {"node-version": "node", "node-version-file": "node"},
    "actions/setup-python": {"python-version": "python"},
    "pnpm/action-setup": {"version": "pnpm"},
    "snok/install-poetry": {"version": "poetry"},
    "abatilo/actions-poetry": {"poetry-version": "poetry"},
    "astral-sh/setup-uv": {"version": "uv"},
}

Read = Callable[[str], "str | None"]


@dataclass(frozen=True)
class Tool:
    name: str
    versions: tuple[str, ...]
    source: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "versions": list(self.versions),
            "source": self.source,
        }


@dataclass(frozen=True)
class Toolchain:
    """What one folder of a repository is built with: the tools CI installs and the `engines` package.json declares."""

    root: str = ""
    tools: tuple[Tool, ...] = ()
    engines: dict[str, str] = field(default_factory=dict)

    def tool(self, name: str) -> Tool | None:
        return next((t for t in self.tools if t.name == name), None)

    def manager(self, name: str) -> Tool | None:
        """The version of package manager `name` CI runs: pinned in CI, in `packageManager`, or for npm the one CI's lowest Node ships."""
        found = self.tool(name)

        if found is not None or name != "npm":
            return found

        node = self.tool("node")
        majors = (
            sorted(m for v in node.versions if (m := major(v)) is not None)
            if node
            else []
        )

        if node is None or not majors or majors[0] not in NODE_NPM:
            return None

        return Tool("npm", (NODE_NPM[majors[0]],), f"the npm Node {majors[0]} ships")

    def as_dict(self) -> dict[str, Any]:
        return {
            "root": self.root,
            "tools": [t.as_dict() for t in self.tools],
            "engines": dict(self.engines),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Toolchain:
        return cls(
            root=str(data.get("root") or ""),
            tools=tuple(
                Tool(
                    str(t["name"]),
                    tuple(map(str, t.get("versions") or ())),
                    str(t.get("source") or ""),
                )
                for t in data.get("tools") or []
                if isinstance(t, dict) and t.get("name")
            ),
            engines={str(k): str(v) for k, v in (data.get("engines") or {}).items()},
        )


def major(version: str) -> int | None:
    match = re.match(r"^\D*?(\d+)", version.strip())

    return int(match.group(1)) if match else None


def _join(root: str, name: str) -> str:
    root = root.strip("/")

    return f"{root}/{name}" if root else name


def _json(text: str | None) -> dict[str, Any]:
    try:
        data = json.loads(text or "{}")
    except ValueError:
        return {}

    return data if isinstance(data, dict) else {}


def _clean(value: str) -> str:
    value = value.split(" #", 1)[0].strip()

    return value.strip("'\"")


def _list(value: str) -> list[str]:
    value = value.strip()

    if value.startswith("[") and value.endswith("]"):
        return [_clean(v) for v in value[1:-1].split(",") if _clean(v)]

    return [_clean(value)] if _clean(value) else []


def _matrices(lines: list[str]) -> dict[str, list[str]]:
    """Every list a workflow's matrix gives a key, inline (`node: [18, 20]`) or as a block."""
    out: dict[str, list[str]] = {}
    inside: int | None = None
    current: tuple[str, int] | None = None

    for raw in lines:
        match = _KEY.match(raw)
        indent = len(raw) - len(raw.lstrip())

        if (
            raw.strip().startswith("- ")
            and current
            and indent > current[1]
            and not match
        ):
            out.setdefault(current[0], []).append(_clean(raw.strip()[2:]))
            continue

        if match is None:
            continue

        _, dash, key, value = match.groups()

        if key == "matrix":
            inside, current = indent, None
            continue

        if inside is not None and indent <= inside and not dash:
            inside = None

        if inside is None:
            continue

        current = (key, indent) if not value else None

        if value:
            out[key] = _list(value)

    return out


def workflow_tools(path: str, text: str, read: Read) -> list[Tool]:
    """The runtimes and managers one workflow sets up, with the matrix entries expanded and `node-version-file` read."""
    lines = text.splitlines()
    matrix = _matrices(lines)
    found: dict[str, list[str]] = {}
    action: tuple[str, int] | None = None

    def add(name: str, values: Iterable[str]) -> None:
        bucket = found.setdefault(name, [])
        bucket += [v for v in values if v and v not in bucket]

    for raw in lines:
        match = _KEY.match(raw)

        for hit in _GLOBAL_NPM.finditer(raw):
            add("npm", [hit.group(1)])

        for hit in _COREPACK.finditer(raw):
            add(hit.group(1), [hit.group(2)])

        for hit in _PIP_TOOL.finditer(raw):
            add(hit.group(1), [hit.group(2)])

        if match is None:
            continue

        indent, _, key, value = match.groups()
        depth = len(indent) + len(match.group(2) or "")

        if key == "uses":
            name = _clean(value).split("@", 1)[0]
            action = (name, depth) if name in _SETUP else None
            continue

        if action is None:
            continue

        if depth <= action[1] and match.group(2):
            action = None
            continue

        tool = _SETUP[action[0]].get(key)

        if tool is None:
            continue

        values = _list(value)
        expanded: list[str] = []

        for v in values:
            ref = _MATRIX.match(v)
            expanded += matrix.get(ref.group(1), []) if ref else [v]

        if key == "node-version-file":
            expanded = [n for v in expanded if (n := _version_file(read(v)))]

        add(tool, [v for v in expanded if "${{" not in v])

    return [Tool(name, tuple(values), path) for name, values in found.items() if values]


def _version_file(text: str | None) -> str | None:
    for line in (text or "").splitlines():
        value = line.split("#", 1)[0].strip()

        if value:
            return value.removeprefix("v")

    return None


def _tool_versions(text: str | None) -> dict[str, str]:
    out: dict[str, str] = {}

    for line in (text or "").splitlines():
        parts = line.split("#", 1)[0].split()

        if len(parts) >= 2 and parts[0] in TOOL_VERSIONS:
            out[TOOL_VERSIONS[parts[0]]] = parts[1]

    return out


def _package_manager(value: Any) -> tuple[str, str] | None:
    if not isinstance(value, str) or "@" not in value:
        return None

    name, _, version = value.partition("@")
    version = version.split("+", 1)[0]

    return (name, version) if name in MANAGERS and version else None


def detect(
    read: Read, workflows: Iterable[str] = (), roots: Iterable[str] = ("",)
) -> list[Toolchain]:
    """One toolchain per root: what CI installs (its workflows win), then what the root pins itself."""
    ci: dict[str, Tool] = {}

    for path in sorted(workflows)[:MAX_WORKFLOWS]:
        text = read(path)

        for tool in workflow_tools(path, text or "", read):
            known = ci.get(tool.name)
            merged = tuple(
                dict.fromkeys((*(known.versions if known else ()), *tool.versions))
            )
            ci[tool.name] = Tool(
                tool.name, merged, known.source if known else tool.source
            )

    out = []

    for root in dict.fromkeys(r.strip("/") for r in roots):
        tools = dict(ci)
        package = _json(read(_join(root, "package.json")))
        pinned = _package_manager(package.get("packageManager"))

        if pinned and pinned[0] not in tools:
            tools[pinned[0]] = Tool(
                pinned[0], (pinned[1],), _join(root, "package.json") + " packageManager"
            )

        for name, kind in VERSION_FILES.items():
            value = _version_file(read(_join(root, name)))

            if value and kind not in tools:
                tools[kind] = Tool(kind, (value,), _join(root, name))

        for kind, value in _tool_versions(read(_join(root, ".tool-versions"))).items():
            if kind not in tools:
                tools[kind] = Tool(kind, (value,), _join(root, ".tool-versions"))

        engines = {
            str(k): str(v)
            for k, v in (package.get("engines") or {}).items()
            if isinstance(v, str)
        }

        if tools or engines:
            out.append(Toolchain(root, tuple(tools.values()), engines))

    return out
