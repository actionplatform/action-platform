"""The tools both MCP servers serve: what each variant takes, and the check that keeps the shared parts alike."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

RULE = (
    "A tool both servers serve keeps its name and the meaning of every parameter they share. "
    "The local variant acts on a checkout on this machine (`project`, default the cwd) and needs no login; "
    "the remote variant acts on an app of the platform (`id` from apps_list) with the account's role and the token's scope. "
    "Work on files of this machine with the local server; read or change what the platform holds (the clone, CI, releases, deployments) with the remote one."
)

SOURCE = (
    "a url[@ref] locally, the name of a repository from templates_list on the platform"
)


@dataclass(frozen=True)
class Variant:
    local: tuple[str, ...] = ()
    remote: tuple[str, ...] = ()
    differs: Mapping[str, str] = field(default_factory=dict)


APP = Variant(local=("project",), remote=("id",))

VARIANTS: dict[str, Variant] = {
    "capabilities": Variant(),
    "mcp_doctor": Variant(),
    "feedback_send": Variant(),
    "branches_rules": Variant(),
    "next_actions": APP,
    "templates_list": Variant(local=("source",)),
    "apps_cloud": Variant(
        local=("project", "cloud"),
        remote=("id", "target"),
        differs={"source": SOURCE},
    ),
    "apps_diagnose": APP,
    "services_add": Variant(
        local=("project", "service"),
        remote=("id", "name"),
        differs={
            "source": SOURCE,
            "provider": "locally the providers this machine's templates list, on the platform any of docker, aws-rds, aws",
        },
    ),
    "branches_audit": Variant(local=("since",), remote=("id",)),
    "branches_push": Variant(
        remote=("id", "pull_request", "title", "body", "draft", "session_id")
    ),
    "branches_start": Variant(
        local=("project", "push", "from_ref", "worktree"),
        remote=("id", "session_id"),
    ),
    "deployments_create": Variant(local=("project",), remote=("id", "background")),
    "deployments_record": Variant(
        local=("project", "app", "failed"), remote=("id", "ok")
    ),
    "deployments_rollback": Variant(
        local=("project", "to_version"),
        remote=("id", "dry_run", "background"),
        differs={
            "target": "optional locally (every target), required on the platform",
            "stage": "optional locally (from the branch), required on the platform",
        },
    ),
    "pipelines_get": Variant(local=("pipeline",), remote=("id", "job")),
    "pipelines_logs": Variant(
        local=("pipeline",),
        remote=("id", "job"),
        differs={
            "number": "required locally, on the platform null reads the latest failed run"
        },
    ),
    "pipelines_queue": Variant(remote=("id",)),
    "pipelines_runs": Variant(
        remote=("id", "status"),
        differs={
            "pipeline": "required locally (the pipeline to read), on the platform a filter"
        },
    ),
    "pull_requests_open": Variant(local=("project",), remote=("id", "session_id")),
    "pull_requests_propose": APP,
    "releases_create": Variant(local=("project",), remote=("id", "branch")),
    "scopes_get": APP,
    "scopes_list": APP,
}

SUCCESSOR = re.compile(r"^Deprecated: `[^`]+` is now `([^`]+)`")


def current(name: str, description: str | None) -> str:
    """The name a tool answers to today: its own, or the one its deprecation notice points to."""
    found = SUCCESSOR.match(description or "")

    return found.group(1) if found else name


def entry(name: str, *descriptions: str | None) -> Variant | None:
    """The declared variants of a tool, found by its name or by the name its deprecation notice points to."""
    for found in (name, *(current(name, d) for d in descriptions)):
        if found in VARIANTS:
            return VARIANTS[found]

    return None


def variants_of(name: str, description: str | None = None) -> dict[str, Any] | None:
    """What the local and the remote variant of a shared tool each take, for `capabilities`; None for a tool only one server serves."""
    variant = entry(name, description)

    if variant is None:
        return None

    return {
        "local": list(variant.local),
        "remote": list(variant.remote),
        "differs": dict(variant.differs),
    }


def _shape(schema: Mapping[str, Any]) -> str:
    return json.dumps({k: v for k, v in schema.items() if k != "title"}, sort_keys=True)


def _params(tool: Any) -> dict[str, Any]:
    return dict(tool.input_schema.get("properties", {}))


def divergences(local: Mapping[str, Any], remote: Mapping[str, Any]) -> list[str]:
    """What breaks the convention between the tools both servers serve: an undeclared tool, a parameter that is not declared for one side, a shared parameter whose type, default or description differ."""
    problems: list[str] = []
    shared = sorted(set(local) & set(remote))

    for name in shared:
        variant = entry(name, local[name].description, remote[name].description)

        if variant is None:
            problems.append(f"{name}: served by both, not declared in VARIANTS")
            continue

        lp, rp = _params(local[name]), _params(remote[name])
        only_local, only_remote = set(lp) - set(rp), set(rp) - set(lp)

        if only_local != set(variant.local):
            problems.append(
                f"{name}: local-only parameters {sorted(only_local)}, declared {sorted(variant.local)}"
            )

        if only_remote != set(variant.remote):
            problems.append(
                f"{name}: remote-only parameters {sorted(only_remote)}, declared {sorted(variant.remote)}"
            )

        for param in sorted(set(lp) & set(rp)):
            if param in variant.differs:
                continue

            if _shape(lp[param]) != _shape(rp[param]):
                problems.append(
                    f"{name}.{param}: local {_shape(lp[param])} != remote {_shape(rp[param])}"
                )

        for param in variant.differs:
            if param not in lp or param not in rp:
                problems.append(f"{name}.{param}: declared as differing, not on both")

    return problems


def stale(local: Mapping[str, Any], remote: Mapping[str, Any]) -> list[str]:
    """Declared tools that one of the servers no longer serves."""
    served = {
        current(name, local[name].description) for name in set(local) & set(remote)
    }

    return sorted(set(VARIANTS) - served - (set(local) & set(remote)))


def render_table() -> str:
    """The Markdown table `docs/use_mcp.md` carries between its variants markers."""
    lines = [
        "| Tool | Local takes | Hosted takes | Differs |",
        "|---|---|---|---|",
    ]

    for name, variant in sorted(VARIANTS.items()):
        local = ", ".join(f"`{p}`" for p in variant.local) or "-"
        remote = ", ".join(f"`{p}`" for p in variant.remote) or "-"
        differs = "; ".join(f"`{p}`: {why}" for p, why in variant.differs.items())
        lines.append(f"| `{name}` | {local} | {remote} | {differs or '-'} |")

    return "\n".join(lines)
