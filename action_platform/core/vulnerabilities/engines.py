"""What a fixed version needs to run: its `engines` and the ranges its releases declare on their dependencies, from the npm registry, and whether an npm version range admits a version."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from typing import Any
from urllib.parse import quote

from action_platform.core import rest
from action_platform.core.exception import ActionPlatformError

REGISTRY = "https://registry.npmjs.org"
TOP = 10**9
ABBREVIATED = "application/vnd.npm.install-v1+json"
DEPENDENCY_TABLES = ("peerDependencies", "optionalDependencies", "dependencies")

Version = tuple[int, int, int]
Comparator = tuple[str, Version]
Call = Callable[..., Any]

_PART = re.compile(r"^v?(\d+|[xX*])?(?:\.(\d+|[xX*]))?(?:\.(\d+|[xX*]))?(?:[-+].*)?$")
_TOKEN = re.compile(r"(<=|>=|<|>|=|\^|~>?)?\s*(v?[\dxX*][\w.+\-*]*|[xX*])")


class NpmRegistry:
    def __init__(self, base: str = REGISTRY, call: Call | None = None) -> None:
        self.base = base.rstrip("/")
        self.call = call or rest.call

    def engines(self, name: str, version: str) -> dict[str, str] | None:
        """The `engines` the registry publishes for `name` at `version`: empty when it declares none, None when the registry cannot say."""
        url = f"{self.base}/{quote(name, safe='@/')}/{quote(version, safe='')}"

        try:
            with rest.transport():
                data = self.call("GET", url, {}, None)
        except ActionPlatformError:
            return None

        if not isinstance(data, dict):
            return None

        engines = data.get("engines")

        if isinstance(engines, list) or not engines:
            return {}

        return {str(k): str(v) for k, v in engines.items() if isinstance(v, str)}

    def dependencies(self, name: str) -> dict[str, dict[str, str]] | None:
        """Every published version of `name` with the range it declares on each dependency, peer and optional ones included; None when the registry cannot say."""
        url = f"{self.base}/{quote(name, safe='@/')}"

        try:
            with rest.transport():
                data = self.call("GET", url, {"accept": ABBREVIATED}, None)
        except ActionPlatformError:
            return None

        versions = data.get("versions") if isinstance(data, dict) else None

        if not isinstance(versions, dict):
            return None

        out: dict[str, dict[str, str]] = {}

        for number, meta in versions.items():
            ranges: dict[str, str] = {}

            for table in DEPENDENCY_TABLES:
                found = meta.get(table) if isinstance(meta, dict) else None

                if isinstance(found, dict):
                    ranges |= {
                        str(k): str(v) for k, v in found.items() if isinstance(v, str)
                    }

            out[str(number)] = ranges

        return out


def _partial(text: str) -> tuple[int | None, int | None, int | None] | None:
    match = _PART.match(text.strip())

    if match is None:
        return None

    parts = []

    for value in match.groups():
        parts.append(None if value is None or not value.isdigit() else int(value))

    for i in range(1, 3):
        if parts[i - 1] is None:
            parts[i] = None

    return parts[0], parts[1], parts[2]


def _filled(parts: tuple[int | None, ...]) -> Version:
    a, b, c = (p or 0 for p in parts)

    return (a, b, c)


def _next(parts: tuple[int | None, int | None, int | None]) -> Version:
    """The first version past a partial one: 1 → 2.0.0, 1.2 → 1.3.0."""
    a, b, _ = parts

    if a is None:
        return (TOP, 0, 0)

    return (a + 1, 0, 0) if b is None else (a, b + 1, 0)


def _comparators(op: str, text: str) -> list[Comparator] | None:
    parts = _partial(text)

    if parts is None:
        return None

    a, b, c = parts
    low = _filled(parts)
    exact = c is not None

    if a is None:
        return [] if op in ("", "=", ">=", "^", "~", "~>", "<=") else [("<", (0, 0, 0))]

    if op in ("", "="):
        return [("=", low)] if exact else [(">=", low), ("<", _next(parts))]

    if op == "^":
        if a > 0 or b is None:
            high = (a + 1, 0, 0)
        elif b > 0 or c is None:
            high = (0, b + 1, 0)
        else:
            high = (0, 0, c + 1)

        return [(">=", low), ("<", high)]

    if op in ("~", "~>"):
        high = (a + 1, 0, 0) if b is None else (a, b + 1, 0)

        return [(">=", low), ("<", high)]

    if op == ">":
        return [(">", low)] if exact else [(">=", _next(parts))]

    if op == "<=":
        return [("<=", low)] if exact else [("<", _next(parts))]

    return [(op, low)]


def parse(spec: str) -> list[list[Comparator]] | None:
    """An npm range as alternatives of comparators; None when it is not one."""
    out = []

    for alternative in spec.split("||"):
        text = alternative.strip()
        hyphen = re.fullmatch(r"(\S+)\s+-\s+(\S+)", text)

        if hyphen:
            low = _comparators(">=", hyphen.group(1))
            high = _comparators("<=", hyphen.group(2))

            if low is None or high is None:
                return None

            out.append(low + high)
            continue

        found: list[Comparator] = []
        rest_text = text

        while rest_text:
            match = _TOKEN.match(rest_text)

            if match is None:
                return None

            items = _comparators(match.group(1) or "", match.group(2))

            if items is None:
                return None

            found += items
            rest_text = rest_text[match.end() :].lstrip()

        out.append(found)

    return out


def version(text: str) -> Version | None:
    parts = _partial(text)

    return None if parts is None or parts[0] is None else _filled(parts)


def _holds(op: str, left: Version, right: Version) -> bool:
    return {
        "=": left == right,
        ">": left > right,
        ">=": left >= right,
        "<": left < right,
        "<=": left <= right,
    }[op]


def admits(spec: str, value: Version) -> bool | None:
    """Whether the npm range `spec` takes `value`; None when `spec` is not a range."""
    alternatives = parse(spec)

    if alternatives is None:
        return None

    return any(all(_holds(op, value, v) for op, v in alt) for alt in alternatives)


def floor(spec: str) -> Version | None:
    """The lowest version the range takes, as far as its lower bounds say."""
    alternatives = parse(spec)

    if not alternatives:
        return None

    lows = []

    for alt in alternatives:
        low = (0, 0, 0)

        for op, v in alt:
            if op in (">=", "=") and v > low:
                low = v
            elif op == ">" and v >= low:
                low = (v[0], v[1], v[2] + 1)

        lows.append(low)

    return min(lows)


def line_top(text: str) -> Version | None:
    """The newest version of a line CI names: 18 → the last 18.x, 18.2 → the last 18.2.x, 18.2.1 itself."""
    parts = _partial(text)

    if parts is None:
        return None

    a, b, c = parts

    if a is None:
        return None

    return (a, b if b is not None else TOP, c if c is not None else TOP)


def label(v: Version) -> str:
    return ".".join(str(p) for p in v)


def dropped(
    needs: str, engines: str | None, lines: Iterable[tuple[str, str]] = ()
) -> list[str]:
    """What the app runs on that a fix needing `needs` no longer takes: the floor of its own `engines` range, and each line (version, where it is set) CI runs."""
    if parse(needs) is None:
        return []

    out = []
    low = floor(engines) if engines else None

    if low is not None and admits(needs, low) is False:
        out.append(f"{label(low)} (engines `{engines}`)")

    for line, source in lines:
        top = line_top(line)

        if top is not None and admits(needs, top) is False:
            out.append(f"{line} (`{source}`)")

    return out
