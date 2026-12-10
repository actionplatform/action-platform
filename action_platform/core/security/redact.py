"""Known secret shapes masked out of CI output before it leaves the platform, and the credentials a repository's url may carry."""

import re
from collections.abc import Iterable
from urllib.parse import urlsplit, urlunsplit

MASK = "****"

PATTERNS = [
    re.compile(
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"
    ),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bglpat-[A-Za-z0-9_\-]{20,}"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
]

LABELLED = re.compile(
    r"(?i)(\b(?:authorization|proxy-authorization)\s*[:=]\s*(?:bearer|basic|token)?\s*)([^\s'\"]{8,})"
)


NOTE = re.compile(r"(?:\x1b?\[8m)?ha:////[A-Za-z0-9+/=]+(?:\x1b?\[0m)?")


def strip_console_notes(text: str) -> str:
    """`text` without the console annotations Jenkins embeds in its log lines (`ha:////...`)."""
    return NOTE.sub("", text)


def redact(text: str, known: Iterable[str] = ()) -> str:
    """`text` with every `known` value and every known secret shape replaced by `MASK`."""
    for value in sorted(known, key=len, reverse=True):
        if value and value in text:
            text = text.replace(value, MASK)

    for pattern in PATTERNS:
        text = pattern.sub(MASK, text)

    return LABELLED.sub(lambda m: m.group(1) + MASK, text)


def without_credentials(url: str) -> str:
    """`url` without the user and password of its authority; unchanged when it has none."""
    parts = urlsplit(url)

    if "@" not in parts.netloc:
        return url

    return urlunsplit(parts._replace(netloc=parts.netloc.rpartition("@")[2]))
