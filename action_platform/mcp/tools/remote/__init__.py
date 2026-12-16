"""Tools that act on a hosted platform through `action-platform login`, not on the local checkout — one module per concern."""

from __future__ import annotations

from typing import Any

from action_platform.mcp.tools.remote import (
    access,
    adoption,
    agents,
    ai_fix,
    approvals,
    apps,
    change_runs,
    ci,
    configuration,
    connections,
    context,
    deploy,
    directory,
    events,
    feedback,
    flow,
    freezes,
    github,
    hub,
    jobs,
    live,
    matrix,
    metrics,
    next_actions,
    notes,
    observe,
    plugins,
    protection,
    release_notes,
    secrets,
    security,
)
from action_platform.remote.client import Remote

MODULES = (
    directory,
    context,
    notes,
    agents,
    events,
    apps,
    flow,
    configuration,
    deploy,
    freezes,
    approvals,
    ci,
    protection,
    security,
    metrics,
    observe,
    ai_fix,
    change_runs,
    release_notes,
    adoption,
    matrix,
    access,
    github,
    hub,
    live,
    secrets,
    plugins,
    feedback,
    next_actions,
)

INTERNAL = (jobs, connections)


def register(mcp: Any, remote: Remote, admin: bool = False) -> None:
    for module in (*MODULES, *INTERNAL) if admin else MODULES:
        module.register(mcp, remote)
