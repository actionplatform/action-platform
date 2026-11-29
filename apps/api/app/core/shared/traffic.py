"""The share of traffic a deployment step aims the new version at."""

from __future__ import annotations

from typing import Any


def target_percent(kind: str, params: dict[str, Any] | None) -> int | None:
    """The share of traffic step `kind` sends to the new version once it is done; None for a step that moves none."""
    params = params or {}

    if kind in ("deploy_new", "shift"):
        return percent(params.get("weight", 100))

    if kind == "replace":
        return percent(params.get("upto", params.get("weight", 100)))

    if kind == "retire_old":
        return 0 if params.get("retire") == "new" else 100

    if kind == "rollback":
        return 0

    return None


def percent(value: Any) -> int:
    try:
        return max(0, min(100, round(float(value))))
    except (TypeError, ValueError):
        return 0
