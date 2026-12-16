"""What an MCP server can do, grouped by domain and read from the tools it registered."""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Annotated, Any

from pydantic import Field

from action_platform import __version__
from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import resource_of
from action_platform.mcp import concepts, convention, glossary, guidance
from action_platform.mcp.annotations import READ_ONLY, ToolError
from action_platform.mcp.tools.remote.since import SINCE, outdated

DOMAINS: dict[str, tuple[str, tuple[str, ...]]] = {
    "orient": (
        "Who you are, what is reachable, the local checkout, templates, written context and feedback to the platform's makers.",
        ("organizations", "templates", "context", "feedback"),
    ),
    "organization": (
        "Projects, teams, members, invitations and the plugin options of the organization.",
        (
            "projects",
            "teams",
            "teams_members",
            "members",
            "members_invitations",
            "plugins_options",
        ),
    ),
    "apps": (
        "Apps: add, configure, clouds, services, health and code hosts.",
        ("apps", "services"),
    ),
    "git_flow": (
        "Issues, branches, commits, pull requests, merge, branch protection, the agent sessions that do the work and the organization's events.",
        ("branches", "branches_worktrees", "pull_requests", "agent_sessions", "events"),
    ),
    "release": (
        "Versions, release notes, readiness and scopes.",
        ("releases", "scopes"),
    ),
    "deploy": (
        "Deployments, rollbacks, approvals, freezes and recorded deliveries.",
        ("deployments",),
    ),
    "ci": ("Pipelines, runs, logs and CI servers.", ("pipelines",)),
    "access": ("Who has access to the organization's services.", ("access",)),
    "security": (
        "Vulnerabilities, scans, fix pull requests and repository settings.",
        ("security",),
    ),
    "hub": (
        "Skills, plugins and assets the organization publishes: search, publish and install them.",
        ("hub",),
    ),
    "live": (
        "Whether the account may publish Action Studio's tasks and routines to Live, and which projects share.",
        ("live",),
    ),
    "secrets": (
        "An app's secrets per scope, their access log, the runtime tokens an application reads them with and the organization's secret connections.",
        ("secrets", "secrets_policy", "services_secrets", "services_secrets_tokens"),
    ),
    "observe": (
        "Logs, metrics, traces and alerts of a deployed app.",
        ("logs", "metrics", "traces", "alerts"),
    ),
}

ALWAYS = "orient"

NAMES: dict[str, str] = {
    "capabilities": "orient",
    "mcp_doctor": "orient",
    "next_actions": "orient",
    "set_app_ci": "ci",
    "list_ci_hosts": "ci",
    "add_ci_host": "ci",
    "test_ci_host": "ci",
    "list_hosts": "apps",
    "set_app_host": "apps",
    "protection_default": "git_flow",
    "set_protection_default": "git_flow",
    "job_status": "internal",
    "job_logs": "internal",
    "test_connection": "internal",
    "connection_fix_prompt": "internal",
}

FLOWS: dict[str, list[str]] = {
    "ship a change": [
        "branches_issue",
        "branches_start",
        "branches_commit",
        "pull_requests_propose",
        "pull_requests_open",
        "pull_requests_merge",
    ],
    "cut and deploy a release": [
        "releases_create",
        "releases_readiness",
        "deployments_create",
        "deployments_wait",
        "apps_diagnose",
    ],
    "undo a deploy": ["deployments_list", "deployments_rollback", "apps_diagnose"],
    "bring in an existing repository": [
        "projects_preview",
        "projects_plan",
        "apps_adopt",
    ],
    "publish and install a skill": ["hub_search", "hub_publish", "hub_install"],
    "keep a secret for an app": [
        "secrets_connections",
        "services_secrets_create",
        "services_secrets_list",
    ],
    "change or remove a secret": [
        "services_secrets_get",
        "services_secrets_update",
        "services_secrets_delete",
    ],
    "let an application read its secrets": [
        "services_secrets_tokens_list",
        "services_secrets_tokens_delete",
    ],
    "limit how long runtime tokens live": [
        "secrets_policy_get",
        "secrets_policy_update",
    ],
    "understand a failing deploy": [
        "deployments_status",
        "deployments_logs",
        "deployments_prompt",
    ],
}

OF_DOMAIN: dict[str, str] = {
    resource: domain
    for domain, (_, resources) in DOMAINS.items()
    for resource in resources
}


def domain_of(name: str) -> str:
    """The domain a tool belongs to; plugin tools that name no resource are `plugins`."""
    if name in NAMES:
        return NAMES[name]

    resource = resource_of(name)

    return OF_DOMAIN.get(resource, "plugins") if resource else "plugins"


def deprecated(description: str | None) -> bool:
    return (description or "").startswith("Deprecated:")


def summary(description: str | None) -> str:
    line = (description or "").strip().split("\n")[0]

    return line if len(line) <= 160 else line[:157].rstrip() + "..."


def describe(tools: Iterable[Any], include_deprecated: bool = False) -> dict[str, Any]:
    """Groups the registered tools by domain: name, one-line summary and whether it writes."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    old = 0

    for tool in sorted(tools, key=lambda t: t.name):
        if deprecated(tool.description):
            old += 1

            if not include_deprecated:
                continue

        hints = tool.annotations
        row: dict[str, Any] = {
            "name": tool.name,
            "summary": summary(tool.description),
            "writes": not (hints and hints.read_only_hint),
            "deprecated": deprecated(tool.description),
        }
        variants = convention.variants_of(tool.name, tool.description)

        if variants is not None:
            row["variants"] = variants

        docs = concepts.docs_for(tool.name)

        if docs is not None:
            row["docs"] = docs

        grouped.setdefault(domain_of(tool.name), []).append(row)

    domains = [
        {"name": name, "summary": text, "tools": grouped.get(name, [])}
        for name, (text, _) in DOMAINS.items()
        if name in grouped
    ]

    for name in ("plugins", "internal"):
        if name in grouped:
            domains.append({"name": name, "summary": "", "tools": grouped[name]})

    return {"domains": domains, "deprecated": old, "docs": concepts.index()}


def check_toolsets(names: list[str]) -> list[str]:
    unknown = [n for n in names if n not in DOMAINS]

    if unknown:
        raise ActionPlatformError(
            f"no toolset {', '.join(unknown)}: use {', '.join(DOMAINS)}"
        )

    return names


def registered(mcp: Any) -> list[Any]:
    return mcp._tool_manager.list_tools()


def apply_toolsets(mcp: Any, names: list[str]) -> None:
    """Keeps only the tools of the chosen domains, plus orientation."""
    keep = {*check_toolsets(names), ALWAYS}

    for tool in registered(mcp):
        if domain_of(tool.name) not in keep:
            mcp.remove_tool(tool.name)


NEEDS = guidance.NEEDS


def permissions(tools: Iterable[Any]) -> dict[str, list[str]]:
    """The permission each current tool's description says it needs, with the tools that need it."""
    needed: dict[str, set[str]] = {}

    for tool in tools:
        if deprecated(tool.description):
            continue

        for permission in NEEDS.findall(tool.description or ""):
            needed.setdefault(permission, set()).add(tool.name)

    return {p: sorted(needed[p]) for p in sorted(needed)}


def render_permissions(tools: Iterable[Any]) -> str:
    """The Markdown table `docs/use_mcp.md` carries between its permissions markers."""
    lines = ["| Permission | Tools |", "|---|---|"]

    for permission, names in permissions(tools).items():
        lines.append(f"| `{permission}` | {', '.join(f'`{n}`' for n in names)} |")

    return "\n".join(lines)


def whats_new() -> dict[str, list[str]]:
    versions: dict[str, list[str]] = {}

    for tool, version in SINCE.items():
        versions.setdefault(version, []).append(tool)

    return {
        version: sorted(versions[version])
        for version in sorted(
            versions, key=lambda v: tuple(int(p) for p in v.split(".")), reverse=True
        )
    }


def _runners(client: Any) -> dict[str, str]:
    try:
        hosts = client.ci_hosts()
    except (ActionPlatformError, OSError) as e:
        return {"check": "ci runners", "status": "warn", "detail": str(e)}

    missing = [f"{h.name or h.base_url}: {h.problem}" for h in hosts if h.problem]

    if not missing:
        return {
            "check": "ci runners",
            "status": "ok",
            "detail": f"{len(hosts)} CI host(s), every runner installed",
        }

    return {"check": "ci runners", "status": "warn", "detail": "; ".join(missing)}


def serve_concept(mcp: Any, topic: str) -> None:
    """Registers one concept page as the resource `mcp://docs/<topic>`."""

    @mcp.resource(
        concepts.uri(topic),
        name=f"docs-{topic}",
        title=concepts.title(topic),
        mime_type="text/markdown",
    )
    def page() -> str:
        return concepts.read(topic)


def register(mcp: Any, client: Any = None, through: Any = None) -> None:
    """Registers `capabilities`, `mcp_doctor` and the `mcp://` resources on a server; `through` registers the tools on a wrapper that adds arguments, such as `profile`."""
    remote = client is not None
    tools = through or mcp

    def capabilities(
        domain: Annotated[
            str | None,
            Field(description=f"One of {', '.join(DOMAINS)}; omitted, every domain"),
        ] = None,
        include_deprecated: Annotated[
            bool,
            Field(description="Also list the deprecated names that still answer"),
        ] = False,
    ) -> dict[str, Any]:
        """What this MCP server can do: its tools grouped by domain with a one-line summary and whether each writes, the usual flows, the concept pages (`docs`, each an `mcp://docs/<topic>` resource, linked from the tools that rely on it), and the `--toolsets` that load only some domains. A tool the local and the hosted server both serve lists what each variant takes under `variants`. Start here when the task is not clear."""
        if domain is not None and domain not in DOMAINS:
            raise ToolError(f"no domain {domain!r}: use {', '.join(DOMAINS)}")

        described = describe(registered(mcp), include_deprecated)

        if domain is not None:
            described["domains"] = [
                d for d in described["domains"] if d["name"] == domain
            ]

        return {
            "server": "remote" if remote else "local",
            "version": __version__,
            "toolsets": list(DOMAINS),
            "shared_tools": convention.RULE,
            "flows": FLOWS,
            **described,
        }

    def mcp_doctor() -> list[dict[str, str]]:
        """Checks this MCP server: its version, how many tools it serves and how many are deprecated names, and, on the hosted server, that the platform answers and the client is recent enough."""
        listed = registered(mcp)
        old = sum(1 for t in listed if deprecated(t.description))
        checks = [
            {"check": "version", "status": "ok", "detail": __version__},
            {
                "check": "tools",
                "status": "ok",
                "detail": f"{len(listed) - old} tools, {old} deprecated names",
            },
        ]

        if not remote:
            return checks

        try:
            who = client.whoami()
        except (ActionPlatformError, OSError) as e:
            return [*checks, {"check": "platform", "status": "fail", "detail": str(e)}]

        scope = ", ".join(who.scope or []) or "none"
        checks.append(
            {
                "check": "platform",
                "status": "ok",
                "detail": f"{client.server}, role {who.role or 'none'}, token scope {scope}",
            }
        )
        checks.append(_runners(client))
        notice = outdated(who.min_client_version)
        checks.append(
            {
                "check": "client version",
                "status": "warn" if notice else "ok",
                "detail": notice or "up to date",
            }
        )

        return checks

    tools.tool(name="capabilities", annotations=READ_ONLY)(capabilities)
    tools.tool(name="mcp_doctor", annotations=READ_ONLY)(mcp_doctor)

    @mcp.resource(
        "mcp://capabilities", name="capabilities", mime_type="application/json"
    )
    def capabilities_resource() -> str:
        return json.dumps(describe(registered(mcp)), indent=2)

    for topic in concepts.pages():
        serve_concept(mcp, topic)

    @mcp.resource("mcp://glossary", name="glossary", mime_type="text/markdown")
    def glossary_resource() -> str:
        return glossary.render()

    @mcp.resource("mcp://whats-new", name="whats-new", mime_type="application/json")
    def whats_new_resource() -> str:
        return json.dumps(whats_new(), indent=2)
