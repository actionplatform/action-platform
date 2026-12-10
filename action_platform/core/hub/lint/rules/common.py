"""Checks every kind shares: safe paths and no secrets."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from action_platform.core.hub.lint.context import Context
from action_platform.core.hub.lint.models import Rule, Severity
from action_platform.core.security.redact import PATTERNS

ASSIGNMENT = re.compile(
    r"""(?ix)
    \b(?:api[_-]?key|secret[_-]?key|access[_-]?key|auth[_-]?token|secret|token|password|passwd)\b
    ["']?\s*[:=]\s*["']?
    (?=[A-Za-z0-9/+_\-]{20,}["'\s,;]*$)
    (?=[A-Za-z0-9/+_\-]*\d)
    [A-Za-z0-9/+_\-]{20,}
    """,
    re.MULTILINE,
)
OPENAI = re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}")
SECRETS = [*PATTERNS, OPENAI]


def unsafe(path: str) -> bool:
    if not path or "\x00" in path or "\\" in path or path.startswith("/"):
        return True

    if re.match(r"^[A-Za-z]:", path):
        return True

    return ".." in PurePosixPath(path).parts


def path_traversal(context: Context) -> str | None:
    bad = [path for path in context.package if unsafe(path)]

    return ", ".join(sorted(bad)[:5]) if bad else None


def leaks(text: str) -> bool:
    return any(pattern.search(text) for pattern in SECRETS) or bool(
        ASSIGNMENT.search(text)
    )


def secret(context: Context) -> str | None:
    found = []

    for path in context.paths:
        content = context.package[path]

        if b"\x00" in content:
            continue

        if leaks(content.decode("utf-8", errors="ignore")):
            found.append(path)

    return ", ".join(found[:5]) if found else None


COMMON = (
    Rule(
        "path-traversal",
        Severity.HARD,
        0,
        "A file path escapes the package",
        "Use relative paths inside the package with no '..', absolute or backslash segments",
        path_traversal,
    ),
    Rule(
        "secret-detected",
        Severity.HARD,
        0,
        "A secret or credential was detected",
        "Remove the key or token from the package and rotate it",
        secret,
    ),
)
