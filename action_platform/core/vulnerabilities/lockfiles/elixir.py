"""mix.lock; mix.exs tells which dependencies are direct."""

from __future__ import annotations

import re

from action_platform.core.vulnerabilities.packages import HEX, Package, from_graph

_ENTRY = re.compile(r'^\s*"[^"]+":\s*\{:hex,\s*:(\w+),\s*"([^"]+)"')
_DEP = re.compile(r"\{:(\w+),")
_DECLARED = re.compile(r"\{:(\w+)\s*,")


def mix_lock(path: str, text: str, companion: str | None = None) -> list[Package]:
    nodes: dict[str, tuple[str, str]] = {}
    edges: dict[str, list[str]] = {}

    for line in text.splitlines():
        m = _ENTRY.match(line)

        if m is None:
            continue

        name = m.group(1)
        nodes[name] = (name, m.group(2))
        edges[name] = _DEP.findall(line[m.end() :])

    roots = None if companion is None else _DECLARED.findall(companion)

    return from_graph(HEX, path, nodes, edges, roots)
