"""go.mod, and go.sum when there is no go.mod next to it; `// indirect` marks the transitive requirements."""

from __future__ import annotations

import re

from action_platform.core.vulnerabilities.packages import GO, Package, package

_REQUIRE = re.compile(r"^(\S+)\s+(v\S+)(?:\s*//\s*(indirect))?")
_REPLACE = re.compile(r"^(\S+)(?:\s+v\S+)?\s*=>\s*(\S+)(?:\s+(v\S+))?")
_SUM = re.compile(r"^(\S+)\s+(v\S+?)(/go\.mod)?\s+h1:")


def _blocks(text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    block: str | None = None

    for raw in text.splitlines():
        line = raw.strip()

        if block is not None:
            if line.startswith(")"):
                block = None
            elif line and not line.startswith("//"):
                out.append((block, line))

            continue

        verb, _, rest = line.partition(" ")
        rest = rest.strip()

        if rest == "(":
            block = verb
        elif rest and verb in ("require", "replace"):
            out.append((verb, rest))

    return out


def go_mod(path: str, text: str, companion: str | None = None) -> list[Package]:
    required: dict[str, tuple[str, bool]] = {}
    replaced: dict[str, tuple[str, str]] = {}

    for verb, line in _blocks(text):
        if verb == "require" and (m := _REQUIRE.match(line)):
            required[m.group(1)] = (m.group(2), m.group(3) is None)
        elif verb == "replace" and (m := _REPLACE.match(line)):
            if m.group(3):
                replaced[m.group(1)] = (m.group(2), m.group(3))
            else:
                replaced[m.group(1)] = ("", "")

    out = []

    for name, (version, direct) in required.items():
        target, new = replaced.get(name, (name, version))

        if not target:
            continue

        out.append(package(GO, target, new or version, path, direct))

    return out


def go_sum(path: str, text: str, companion: str | None = None) -> list[Package]:
    """Without a go.mod every module is of unknown directness; with one, go.mod already says it all."""
    if companion is not None:
        return []

    found: dict[tuple[str, str], Package] = {}

    for line in text.splitlines():
        m = _SUM.match(line.strip())

        if m is None or m.group(3):
            continue

        found.setdefault(
            (m.group(1), m.group(2)), package(GO, m.group(1), m.group(2), path)
        )

    return list(found.values())
