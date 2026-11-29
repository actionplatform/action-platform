"""The traffic split a deployment run step by step leaves in effect: what the provider reported after its last traffic step, else what that step aimed at."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session as DbSession

from app.core.db.models import Deployment, DeploymentStep
from app.core.shared.traffic import percent, target_percent
from app.repositories.deployments import DeploymentHistory, RolloutStore

MOVES = ("deploy_new", "shift", "replace", "retire_old", "rollback")
DONE = ("succeeded", "skipped")


def traffic_for(db: DbSession, row: Deployment) -> dict[str, Any] | None:
    """The split of a deployment run step by step; None for one deployed in one go."""
    return traffics(db, [row]).get(row.id)


def traffics(db: DbSession, rows: list[Deployment]) -> dict[str, dict[str, Any]]:
    """deployment id → its split, for each of `rows` run step by step; two queries whatever the number of rows."""
    stepped = [
        r for r in rows if (r.strategy or "recreate") != "recreate" or r.operations
    ]
    steps = RolloutStore(db).steps_of([r.id for r in stepped])
    planned = [r for r in stepped if r.id in steps]
    previous = DeploymentHistory(db).previous_releases(planned)
    found: dict[str, dict[str, Any]] = {}

    for row in planned:
        traffic = traffic_of(row, steps[row.id], previous.get(row.id))

        if traffic is not None:
            found[row.id] = traffic

    return found


def traffic_of(
    row: Deployment, steps: list[DeploymentStep], previous_release: str | None
) -> dict[str, Any] | None:
    """`current_*` is the version serving before this deployment, `new_*` the one it ships; `observed` says the provider reported it, otherwise it is the last finished step's target; `first_deploy` says nothing served before it, so there is no current version."""
    base = {
        "current_release": previous_release,
        "new_release": row.version,
        "current_version": previous_release,
        "new_version": row.version,
        "observed": False,
        "first_deploy": False,
        "at": None,
        "step": None,
    }
    found: dict[str, Any] | None = None

    for step in steps:
        if step.status not in DONE:
            continue

        data = _loads(step.result).get("data") or {}

        if data.get("first_deploy"):
            base = {
                **base,
                "first_deploy": True,
                "current_release": None,
                "current_version": None,
            }

        if step.status == "skipped" and data.get("alone"):
            continue

        reported = _reported(step)

        if reported is not None:
            found = {**base, **reported, "observed": True}
        elif data.get("alone"):
            found = {
                **base,
                "current_version": None,
                "new_percent": 100,
                "current_percent": 0,
            }
        elif step.kind in MOVES:
            aimed = target_percent(step.kind, _loads(step.params))

            if aimed is None:
                continue

            found = {**base, "new_percent": aimed, "current_percent": 100 - aimed}
        else:
            continue

        found["at"] = step.finished_at
        found["step"] = step.position

    if found is None:
        return {**base, "new_percent": 0, "current_percent": 100} if steps else None

    return found


def _reported(step: DeploymentStep) -> dict[str, Any] | None:
    data = (_loads(step.result).get("data") or {}).get("traffic")

    if not isinstance(data, dict) or "new_percent" not in data:
        return None

    new = percent(data.get("new_percent"))
    out: dict[str, Any] = {
        "new_percent": new,
        "current_percent": percent(data.get("current_percent", 100 - new)),
    }

    for key in ("current_version", "new_version"):
        if data.get(key) is not None:
            out[key] = str(data[key])

    return out


def _loads(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw

    try:
        found = json.loads(raw or "{}")
    except ValueError:
        return {}

    return found if isinstance(found, dict) else {}
