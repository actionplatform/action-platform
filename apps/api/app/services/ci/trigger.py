"""The label of what started a CI run, cleaned of the markup and empty placeholders a CI puts in its cause text."""

from __future__ import annotations

import html
import re

EMPTY_PR = re.compile(r"^(?:PR|pull request)\s*#(?!\s*\d)", re.IGNORECASE)
PUSH = re.compile(r"^push to (?:refs/heads/)?(.+)$", re.IGNORECASE)
SEPARATOR = " / "


def clean_trigger(text: str | None) -> str | None:
    """`text` with its HTML entities decoded once, any PR label without a number dropped, and a push shown as `push to <branch>`."""
    if not text:
        return None

    parts = []

    for part in html.unescape(text).split(SEPARATOR):
        part = part.strip()
        push = PUSH.match(part)

        if not part or EMPTY_PR.match(part):
            continue

        parts.append(f"push to {push.group(1).strip()}" if push else part)

    return SEPARATOR.join(parts) or None
