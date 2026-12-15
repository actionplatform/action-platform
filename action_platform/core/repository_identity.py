"""Which repository a git URL names: host, owner and name, the same for https, ssh and scp forms."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

SCP = re.compile(r"^(?:[^@/:]+@)?(?P<host>[^:/]+):(?P<path>.+)$")


@dataclass(frozen=True)
class RepositoryIdentity:
    host: str
    owner: str
    name: str

    @property
    def key(self) -> str:
        return f"{self.owner}/{self.name}"


def _clean(text: str) -> str:
    text = text.strip()

    while True:
        trimmed = text.rstrip("/").removesuffix(".git")

        if trimmed == text:
            return text

        text = trimmed


def _split(text: str) -> tuple[str, str]:
    if "://" in text:
        parts = urlsplit(text)

        return (parts.hostname or "").lower(), parts.path

    scp = SCP.match(text)

    if scp:
        return scp["host"].lower(), scp["path"]

    head, _, rest = text.partition("/")

    if "." in head and "/" in rest:
        return head.lower(), rest

    return "", text


def parse_repository(url: str) -> RepositoryIdentity | None:
    """The identity `url` names, or None when it has no owner and name."""
    host, path = _split(_clean(url))
    parts = [p for p in _clean(path).split("/") if p]

    if len(parts) < 2:
        return None

    return RepositoryIdentity(
        host=host,
        owner="/".join(parts[:-1]).lower(),
        name=parts[-1].lower(),
    )


def repository_key(url: str) -> str:
    """owner/name of a git URL or slug, lowercased, or an empty string when it names none."""
    identity = parse_repository(url)

    return identity.key if identity else ""
