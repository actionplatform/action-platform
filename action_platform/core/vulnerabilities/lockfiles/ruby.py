"""Gemfile.lock; the DEPENDENCIES section lists the direct gems, the GEM section pins every one."""

from __future__ import annotations

import re

from action_platform.core.vulnerabilities.packages import RUBYGEMS, Package, from_graph

_SPEC = re.compile(r"^ {4}(\S+) \(([^)]+)\)$")
_CHILD = re.compile(r"^ {6}(\S+)(?: \(.*\))?$")
_DIRECT = re.compile(r"^ {2}(\S+?)!?(?: \(.*\))?$")
_PLATFORM = re.compile(r"^(\d[\w.]*?)-[A-Za-z].*$")


def _version(value: str) -> str:
    m = _PLATFORM.match(value)

    return m.group(1) if m else value


def gemfile_lock(path: str, text: str, companion: str | None = None) -> list[Package]:
    nodes: dict[str, tuple[str, str]] = {}
    edges: dict[str, list[str]] = {}
    roots: list[str] = []
    section = ""
    current: str | None = None
    registry = False

    for line in text.splitlines():
        if line and not line.startswith(" "):
            section = line.strip()
            current = None
            registry = False
            continue

        if section == "DEPENDENCIES":
            if m := _DIRECT.match(line):
                roots.append(m.group(1))

            continue

        if section not in ("GEM", "PATH", "GIT"):
            continue

        if line.strip() == "specs:":
            registry = section == "GEM"
            continue

        if m := _SPEC.match(line):
            current = m.group(1) if registry else None

            if current:
                nodes[current] = (current, _version(m.group(2)))
                edges.setdefault(current, [])
        elif current and (m := _CHILD.match(line)):
            edges[current].append(m.group(1))

    return from_graph(RUBYGEMS, path, nodes, edges, roots or None)
