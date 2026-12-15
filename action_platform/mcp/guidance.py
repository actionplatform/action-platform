"""What a tool answer says beyond its result: the tools that usually follow it, and for a refusal the permission it lacks."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

NEEDS = re.compile(r"[Nn]eeds?\s+(?:the\s+)?([a-z]+\.[a-z]+)")

REFUSED = (401, 403)

WHOAMI = (
    "organizations_whoami shows your role, the token's scope and what it can do (`can`)"
)


def needed(doc: str | None) -> list[str]:
    """The permissions a tool's description says it needs, in the order it names them."""
    return list(dict.fromkeys(NEEDS.findall(doc or "")))


def refused(error: Exception) -> bool:
    return getattr(error, "status", None) in REFUSED


def refusal(error: Exception, doc: str | None) -> str:
    """The platform's refusal, completed with the permission the tool needs, where a role or a token scope grants it, and the tool that shows what the caller has."""
    text = str(error)
    missing = [p for p in needed(doc) if p not in text]
    parts = [text]

    if getattr(error, "status", None) == 401:
        parts.append(
            f"the token is missing, expired or revoked: log in again with `action-platform login`; {WHOAMI}"
        )

        return ". ".join(parts)

    if missing:
        parts.append(f"this action needs the permission {', '.join(missing)}")
    elif not needed(doc):
        parts.append("this action needs a role or a token scope the caller lacks")

    parts.append(
        f"a role grants it (an owner or admin of the organization, or the project's team maintainer, changes it) and a token scope narrows it (`action-platform login --scope read,write,release,admin` mints a wider one); {WHOAMI}"
    )

    if getattr(error, "next_step", None):
        parts.append(f"next: {error.next_step}")

    return ". ".join(parts)


def attach(result: Mapping[str, Any], steps: list[dict[str, str]]) -> dict[str, Any]:
    """A tool result with `next_steps` in its structured content and a closing text block for clients that read only the text."""
    structured = result.get("structuredContent")
    content = result.get("content")
    answer = dict(result)

    if isinstance(structured, dict):
        answer["structuredContent"] = {**structured, "next_steps": steps}

    if isinstance(content, list):
        text = "Next steps: " + "; ".join(f"{s['tool']} ({s['reason']})" for s in steps)
        answer["content"] = [*content, {"type": "text", "text": text}]

    return answer
