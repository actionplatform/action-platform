"""Release tags: `v1.2.3` for the root, `web/v1.2.3` for a component."""

from __future__ import annotations

import re
from collections.abc import Iterable

TAG = re.compile(r"^(?:(?P<component>[A-Za-z0-9_.-]+)/)?v?(?P<version>\d.*)$")


def parse_tag(tag: str) -> tuple[str, str] | None:
    """(component, version) of a version tag, None for any other tag."""
    found = TAG.match(tag.strip())

    if found is None:
        return None

    return found.group("component") or "", found.group("version")


def split_tag(tag: str) -> tuple[str, str]:
    """(component, version) of a tag: `v1.2.3` gives ("", "1.2.3"), `web/v1.2.3` gives ("web", "1.2.3")."""
    return parse_tag(tag) or ("", tag.strip())


def join_tag(component: str, version: str) -> str:
    return f"{component}/v{version}" if component else f"v{version}"


def normalize_tag(value: str) -> str:
    """The tag a user's input names: a bare `1.4.0` means `v1.4.0`, anything else is kept."""
    parsed = parse_tag(value)

    return join_tag(*parsed) if parsed else value.strip()


def released_at(tags: Iterable[str], component: str, prerelease: bool) -> str | None:
    """The version tag of `component` among the tags of one commit in the same series — a prerelease or a stable one; None when the commit has none."""
    for tag in sorted(tags):
        parsed = parse_tag(tag)

        if parsed is None or parsed[0] != component:
            continue

        if ("-" in parsed[1]) == prerelease:
            return tag

    return None
