"""The concept pages of the docs, served as `mcp://docs/<topic>` resources so an agent reads what the tools rely on."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from action_platform.core.operations import resource_of

ROOT = Path(__file__).resolve().parents[2] / "docs"

PREFIX = "concept_"

SCHEME = "mcp://docs/"

BY_RESOURCE: dict[str, str] = {
    "branches": "git-flow",
    "pull_requests": "git-flow",
    "releases": "releases",
    "scopes": "scopes",
    "deployments": "deployments",
    "templates": "templates",
    "access": "service-access",
    "agent_sessions": "agent-sessions",
    "secrets": "secrets",
    "secrets_policy": "secrets",
    "services_secrets": "secrets",
    "services_secrets_tokens": "secrets",
    "hub": "hub",
    "logs": "observability",
    "metrics": "observability",
    "traces": "observability",
    "alerts": "observability",
    "members": "access-control",
    "members_invitations": "access-control",
    "teams": "access-control",
    "teams_members": "access-control",
    "organizations": "identity",
}

BY_TOOL: dict[str, str] = {
    "deployments_freezes": "freezes",
    "deployments_approvals": "approvals",
    "deployments_decide": "approvals",
    "apps_manifest": "manifest",
    "apps_configure": "manifest",
    "branches_protection": "git-flow",
    "branches_protect": "git-flow",
    "branches_prune": "git-flow",
}


def topic_of(path: Path) -> str:
    return path.stem.removeprefix(PREFIX).replace("_", "-")


@lru_cache(maxsize=1)
def pages() -> dict[str, Path]:
    """Every `docs/concept_*.md` by topic, `concept_git_flow.md` being `git-flow`."""
    return {topic_of(p): p for p in sorted(ROOT.glob(f"{PREFIX}*.md"))}


def uri(topic: str) -> str:
    return f"{SCHEME}{topic}"


def title(topic: str) -> str:
    for line in read(topic).splitlines():
        if line.startswith("# "):
            return line.removeprefix("# ").strip()

    return topic


def read(topic: str) -> str:
    return pages()[topic].read_text(encoding="utf-8")


def index() -> list[dict[str, str]]:
    """The topics with their `mcp://docs/<topic>` address and title."""
    return [{"topic": t, "uri": uri(t), "title": title(t)} for t in pages()]


def docs_for(tool: str) -> str | None:
    """The address of the concept page a tool relies on, from its name or its resource."""
    topic = BY_TOOL.get(tool)

    if topic is None:
        resource = resource_of(tool)
        topic = BY_RESOURCE.get(resource) if resource else None

    return uri(topic) if topic in pages() else None
