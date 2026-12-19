"""The tools that usually follow a tool that changes something or previews a change, read from the catalog's flows."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from action_platform.mcp import catalog, convention, guidance

LIMIT = 3

READ_BACK = ("get", "status", "list")

PREVIEWS = ("propose", "preview", "plan")

EXTRA: dict[str, tuple[tuple[str, str], ...]] = {
    "pull_requests_open": (
        ("pipelines_checks", "wait for the checks of the pull request"),
        ("pipelines_runs", "read the CI runs of the branch"),
        ("pull_requests_merge", "merge it once CI is green and the reviews are in"),
    ),
    "pull_requests_merge": (
        ("releases_create", "cut the release when the merge reached main or master"),
        ("branches_sync", "bring develop up to date with what was merged"),
    ),
    "agent_sessions_create": (
        ("branches_start", "start the branch; the platform adds it to the session"),
    ),
    "branches_prune": (("branches_list", "read the branches that are left"),),
    "branches_push": (
        ("pull_requests_open", "open the pull request for the pushed branch"),
        ("pipelines_runs", "read the CI runs of the branch"),
    ),
    "branches_worktrees_remove": (
        ("branches_start", "start the next piece of work"),
        ("branches_sync", "bring develop up to date with what was merged"),
    ),
    "apps_cloud": (
        ("branches_commit", "commit what it changed in the clone"),
        ("deployments_readiness", "check that a release can reach a scope"),
    ),
    "services_add": (
        ("branches_commit", "commit what it changed in the clone"),
        ("deployments_readiness", "check that a release can reach a scope"),
    ),
    "deployments_record": (
        ("deployments_list", "see it among the app's deployments"),
        ("apps_diagnose", "check what is deployed"),
    ),
    "feedback_send": (
        ("mcp_doctor", "check the server and the platform when the failure repeats"),
    ),
    "teams_update": (("teams_list", "read the team back"),),
    "teams_delete": (("teams_list", "confirm the team is gone"),),
    "teams_members_add": (("teams_list", "read the team's members back"),),
    "teams_members_update": (("teams_list", "read the team's members back"),),
    "teams_members_remove": (("teams_list", "read the team's members back"),),
    "plugins_options_update": (
        ("releases_readiness", "check that a release can reach a scope with it"),
    ),
    "set_protection_default": (
        ("protection_default", "read the default back"),
        ("branches_protection", "read what an app's code host enforces"),
    ),
    "set_app_ci": (
        ("pipelines_link", "read the CI link back"),
        ("pipelines_runs", "read the runs it imports"),
    ),
    "add_ci_host": (("test_ci_host", "check that the CI host answers"),),
    "set_app_host": (("apps_get", "read the app back"),),
    "access_grant": (("access_audit", "see the drift that remains"),),
    "access_revoke": (("access_audit", "see the drift that remains"),),
    "access_offboard": (("access_audit", "see the drift that remains"),),
    "access_sync": (("access_audit", "see the drift that remains"),),
}


def properties_of(tool: Any) -> dict[str, Any]:
    schema = getattr(tool, "input_schema", None) or getattr(tool, "parameters", {})

    return schema.get("properties", {})


def current(name: str, tool: Any) -> str:
    return convention.current(name, tool.description)


def previews(name: str, tool: Any) -> bool:
    """A tool that shows what it would do before doing it."""
    verb = name.rsplit("_", 1)[-1]

    return "dry_run" in properties_of(tool) or verb in PREVIEWS


def writes(tool: Any) -> bool:
    hints = tool.annotations

    return not (hints and hints.read_only_hint)


def follows(name: str, tool: Any) -> bool:
    """Whether the tool's answer carries `next_steps`: it changes something or previews a change."""
    return writes(tool) or previews(current(name, tool), tool)


def _step(name: str, reason: str) -> dict[str, str]:
    return {"tool": name, "reason": reason}


def _of_flows(name: str, available: Mapping[str, Any]) -> list[dict[str, str]]:
    found = []

    for flow, tools in catalog.FLOWS.items():
        if name not in tools:
            continue

        for later in tools[tools.index(name) + 1 :]:
            if later in available:
                found.append(_step(later, f"next in '{flow}'"))
                break

    return found


def _read_back(name: str, available: Mapping[str, Any]) -> list[dict[str, str]]:
    resource = catalog.resource_of(name)

    if resource is None:
        return []

    return [
        _step(f"{resource}_{verb}", "read it back to confirm the change")
        for verb in READ_BACK
        if f"{resource}_{verb}" in available and f"{resource}_{verb}" != name
    ][:1]


def steps_for(
    name: str,
    tool: Any,
    arguments: Mapping[str, Any],
    available: Mapping[str, Any],
) -> list[dict[str, str]]:
    """The tools to call next, each with why, for a tool that changes something or previews a change; empty for a read."""
    if not follows(name, tool):
        return []

    own = current(name, tool)
    properties = properties_of(tool)
    steps: list[dict[str, str]] = []
    asked = False

    if "dry_run" in properties:
        asked = bool(
            arguments.get("dry_run", properties["dry_run"].get("default", True))
        )

        if asked:
            steps.append(
                _step(
                    own,
                    "call again with dry_run=false once the user has seen this and agreed",
                )
            )

    steps.extend(_step(n, why) for n, why in EXTRA.get(own, ()) if n in available)

    if own not in EXTRA:
        steps.extend(_of_flows(own, available))

    if all(s["tool"] == own for s in steps):
        steps.extend(_read_back(own, available))

    unique = {s["tool"]: s for s in reversed(steps)}

    return [s for s in steps if unique[s["tool"]] is s][:LIMIT]


def middleware(mcp: Any):
    """Appends `next_steps` to the answer of every tool that changes something or previews a change."""

    async def run(ctx, call_next):
        result = await call_next(ctx)

        if ctx.method != "tools/call" or not isinstance(result, dict):
            return result

        if result.get("isError"):
            return result

        name = ctx.params.get("name")
        tools = {t.name: t for t in catalog.registered(mcp)}
        tool = tools.get(name)

        if tool is None:
            return result

        available = {
            n: t for n, t in tools.items() if not catalog.deprecated(t.description)
        }
        steps = steps_for(name, tool, ctx.params.get("arguments") or {}, available)

        return guidance.attach(result, steps) if steps else result

    return run
