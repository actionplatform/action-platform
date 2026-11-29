"""A dependency as a lockfile pins it, named the way OSV.dev expects for its ecosystem, and the order of versions the fix is chosen by."""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Hashable, Iterable, Mapping
from dataclasses import dataclass
from typing import TypeVar

PYPI = "PyPI"
NPM = "npm"
GO = "Go"
CRATES = "crates.io"
PACKAGIST = "Packagist"
RUBYGEMS = "RubyGems"
MAVEN = "Maven"
NUGET = "NuGet"
HEX = "Hex"
SWIFT = "SwiftURL"
ECOSYSTEMS = (PYPI, NPM, GO, CRATES, PACKAGIST, RUBYGEMS, MAVEN, NUGET, HEX, SWIFT)

_PEP503 = re.compile(r"[-_.]+")
_TOKEN = re.compile(r"\d+|[a-zA-Z]+")
K = TypeVar("K", bound=Hashable)


@dataclass(frozen=True)
class Package:
    ecosystem: str
    name: str
    version: str
    manifest: str = ""
    direct: bool | None = None
    path: tuple[str, ...] | None = None
    dev: bool | None = None

    @property
    def key(self) -> tuple[str, str, str]:
        return (self.ecosystem, self.name, self.version)

    @property
    def label(self) -> str:
        return f"{self.name} {self.version}"


def osv_name(ecosystem: str, name: str) -> str:
    if ecosystem == PYPI:
        return _PEP503.sub("-", name).lower()

    if ecosystem == SWIFT:
        url = re.sub(r"^[a-z+]+://", "", name.strip()).removeprefix("git@")
        url = url.replace(":", "/", 1) if "/" not in url.split(":", 1)[0] else url

        return url.removesuffix(".git").removesuffix("/")

    return name


def osv_version(ecosystem: str, version: str) -> str:
    value = version.strip()

    if ecosystem in (GO, PACKAGIST, SWIFT):
        value = value.removeprefix("v")

    if ecosystem == GO:
        value = value.removesuffix("+incompatible")

    return value


def package(
    ecosystem: str,
    name: str,
    version: str,
    manifest: str = "",
    direct: bool | None = None,
    path: tuple[str, ...] | None = None,
    dev: bool | None = None,
) -> Package:
    return Package(
        ecosystem,
        osv_name(ecosystem, name),
        osv_version(ecosystem, version),
        manifest,
        direct,
        path,
        dev,
    )


def version_key(version: str) -> tuple[tuple[int, int, str], ...]:
    """A key that orders versions of most ecosystems: numbers by value, a word before the end (a pre-release) and the end before a number."""
    core = version.strip().removeprefix("v").split("+", 1)[0]

    return tuple(
        (2, int(t), "") if t.isdigit() else (0, 0, t.lower())
        for t in _TOKEN.findall(core)
    )


def major_line(version: str) -> tuple[int, ...]:
    """The release line semver keeps compatible: the major, or `0.minor` below 1.0."""
    numbers = [
        int(t) for t in _TOKEN.findall(version.strip().removeprefix("v")) if t.isdigit()
    ]
    numbers += [0] * (2 - len(numbers))

    return (numbers[0],) if numbers[0] else (0, numbers[1])


def compare(a: str, b: str) -> int:
    left, right = list(version_key(a)), list(version_key(b))
    size = max(len(left), len(right))
    end = (1, 0, "")
    left += [end] * (size - len(left))
    right += [end] * (size - len(right))

    return (left > right) - (left < right)


def shortest_paths(
    edges: Mapping[K, Iterable[K]], roots: Iterable[K]
) -> dict[K, tuple[K, ...]]:
    """For every node reachable from `roots`, the shortest chain of nodes from a root to it."""
    found: dict[K, tuple[K, ...]] = {}
    queue: deque[K] = deque()

    for root in roots:
        if root in edges and root not in found:
            found[root] = (root,)
            queue.append(root)

    while queue:
        node = queue.popleft()

        for child in edges.get(node, ()):
            if child in edges and child not in found:
                found[child] = (*found[node], child)
                queue.append(child)

    return found


def reach(edges: Mapping[K, Iterable[K]], roots: Iterable[K]) -> set[K]:
    seen: set[K] = set()
    queue: deque[K] = deque(roots)

    while queue:
        node = queue.popleft()

        if node in seen:
            continue

        seen.add(node)
        queue.extend(edges.get(node, ()))

    return seen


def dev_by_reach(
    edges: Mapping[K, Iterable[K]], runtime: Iterable[K], dev: Iterable[K]
) -> dict[K, bool]:
    """False for every node a runtime root pulls in, True for one only a dev root does; nodes neither reaches are left out."""
    live = reach(edges, runtime)
    out = {k: True for k in reach(edges, dev) if k not in live}

    return out | {k: False for k in live}


def from_graph(
    ecosystem: str,
    manifest: str,
    nodes: Mapping[K, tuple[str, str]],
    edges: Mapping[K, Iterable[K]],
    roots: Iterable[K] | None,
    dev: Mapping[K, bool] | None = None,
) -> list[Package]:
    """The packages of a lockfile's graph; with `roots` (the direct dependencies), whether each is direct and the chain that pulls it in; with `dev`, whether each is only a development dependency."""
    scope = dev or {}

    if roots is None:
        return [
            package(ecosystem, n, v, manifest, dev=scope.get(k))
            for k, (n, v) in nodes.items()
        ]

    direct = [r for r in roots if r in nodes]
    paths = shortest_paths({k: list(edges.get(k, ())) for k in nodes}, direct)
    tops = set(direct)
    out = []

    for key, (name, version) in nodes.items():
        chain = paths.get(key)
        out.append(
            package(
                ecosystem,
                name,
                version,
                manifest,
                direct=key in tops,
                path=tuple(f"{nodes[c][0]} {nodes[c][1]}" for c in chain)
                if chain
                else None,
                dev=scope.get(key),
            )
        )

    return out
