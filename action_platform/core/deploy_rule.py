"""The rule every deploy follows, in the words setup, adoption and the agent tools repeat."""

from __future__ import annotations

import re

RULE = (
    "A deploy starts only when the platform dispatches the target's workflow with "
    "`workflow_dispatch` (inputs `version`, without the `v`, and `registry`) on an existing "
    "release tag. A workflow triggered by `release: published` or `push: tags` starts a "
    "deploy by creating a release, which breaks the rule: never write one."
)

HINT = "give the workflow `on: workflow_dispatch` with inputs `version` and `registry` and drop its `release` and tag `push` triggers"

EVENT = re.compile(r"^(?P<indent>\s*)(?P<key>[A-Za-z_-]+)\s*:\s*(?P<rest>.*)$")

ON = re.compile(r"^(?:on|\"on\"|'on')\s*:\s*(?P<rest>.*)$")


def starting_triggers(text: str) -> list[str]:
    """The triggers of a GitHub Actions workflow that start a deploy on their own: `release` and a `push` filtered by `tags`."""
    lines = [
        line.rstrip()
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    block = _on_block(lines)

    if block is None:
        return []

    head, body = block
    found: list[str] = []

    if head:
        events = re.findall(r"[A-Za-z_-]+", head)

        if "release" in events:
            found.append("release")

        if "push" in events and "tags" in events:
            found.append("push tags")

        return found

    events = _events(body)

    if "release" in events:
        found.append("release")

    if "push" in events and _filters_tags(events["push"]):
        found.append("push tags")

    return found


def _filters_tags(lines: list[str]) -> bool:
    keys = [m.group("key") for m in map(EVENT.match, lines) if m]

    return "tags" in keys


def _on_block(lines: list[str]) -> tuple[str, list[str]] | None:
    for index, line in enumerate(lines):
        found = ON.match(line)

        if found is None:
            continue

        body: list[str] = []

        for follower in lines[index + 1 :]:
            if not follower[0].isspace():
                break

            body.append(follower)

        return found.group("rest"), body

    return None


def _events(body: list[str]) -> dict[str, list[str]]:
    if not body:
        return {}

    base = min(len(line) - len(line.lstrip()) for line in body)
    events: dict[str, list[str]] = {}
    current: str | None = None

    for line in body:
        indent = len(line) - len(line.lstrip())
        found = EVENT.match(line)

        if indent == base:
            current = found.group("key") if found else line.strip().lstrip("- ")
            events[current] = []

            continue

        if current is not None:
            events[current].append(line)

    return events
