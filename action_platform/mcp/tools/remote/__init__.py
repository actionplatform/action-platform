"""Tools that act on a hosted platform through `action-platform login`, not on the local checkout — one module per concern."""

from __future__ import annotations

from typing import Any

from action_platform.mcp.tools.remote import (
    access,
    adoption,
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
    flow,
    freezes,
    github,
    jobs,
    matrix,
    metrics,
    observe,
    protection,
    release_notes,
    security,
)
from action_platform.remote.client import Remote

MODULES = (
    directory,
    context,
    apps,
    flow,
    configuration,
    deploy,
    freezes,
    approvals,
    jobs,
    ci,
    protection,
    security,
    metrics,
    observe,
    ai_fix,
    change_runs,
    release_notes,
    connections,
    adoption,
    matrix,
    access,
    github,
)


def register(mcp: Any, remote: Remote) -> None:
    for module in MODULES:
        module.register(mcp, remote)
