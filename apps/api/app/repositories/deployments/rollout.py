"""The plan of a deployment as rows: its steps in order, the events, and the deployments that still hold their scope."""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import Deployment, DeploymentEvent, DeploymentStep
from app.core.shared.clock import now

ACTIVE_STEP = ("pending", "running", "waiting")
DONE_STEP = ("succeeded", "failed", "skipped", "cancelled")
HELD = ("running", "paused", "awaiting_approval", "rolling_back")


def loads(raw: str | None, default: Any = None) -> Any:
    if not raw:
        return default

    try:
        return json.loads(raw)
    except ValueError:
        return default


def dumps(value: Any) -> str:
    return json.dumps(value, default=str)


class RolloutStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def deployment(self, id: str, app_id: str | None = None) -> Deployment | None:
        row = self.db.get(Deployment, id)

        if row is None or (app_id is not None and row.app_id != app_id):
            return None

        return row

    def steps(self, deployment_id: str) -> list[DeploymentStep]:
        return list(
            self.db.scalars(
                select(DeploymentStep)
                .where(DeploymentStep.deployment_id == deployment_id)
                .order_by(DeploymentStep.position)
            )
        )

    def steps_of(
        self, deployment_ids: list[str], app_id: str | None = None
    ) -> dict[str, list[DeploymentStep]]:
        """deployment id → its steps in order, for every deployment in `deployment_ids` that has any; only `app_id`'s deployments when given."""
        found: dict[str, list[DeploymentStep]] = {}

        if not deployment_ids:
            return found

        stmt = select(DeploymentStep).where(
            DeploymentStep.deployment_id.in_(deployment_ids)
        )

        if app_id is not None:
            stmt = stmt.join(
                Deployment, Deployment.id == DeploymentStep.deployment_id
            ).where(Deployment.app_id == app_id)

        for step in self.db.scalars(
            stmt.order_by(DeploymentStep.deployment_id, DeploymentStep.position)
        ):
            found.setdefault(step.deployment_id, []).append(step)

        return found

    def current(self, deployment_id: str) -> DeploymentStep | None:
        return self.db.scalar(
            select(DeploymentStep)
            .where(
                DeploymentStep.deployment_id == deployment_id,
                DeploymentStep.status.in_(ACTIVE_STEP),
            )
            .order_by(DeploymentStep.position)
            .limit(1)
        )

    def plan(
        self, deployment: Deployment, steps: list[dict[str, Any]]
    ) -> list[DeploymentStep]:
        rows = [
            DeploymentStep(
                id=str(uuid.uuid4()),
                deployment_id=deployment.id,
                position=position,
                kind=step["kind"],
                params=dumps(step.get("params") or {}),
                status="pending",
                attempts=0,
            )
            for position, step in enumerate(steps)
        ]
        self.db.add_all(rows)
        self.db.flush()

        return rows

    def append(
        self, deployment_id: str, kind: str, params: dict[str, Any]
    ) -> DeploymentStep:
        last = self.db.scalar(
            select(func.max(DeploymentStep.position)).where(
                DeploymentStep.deployment_id == deployment_id
            )
        )
        row = DeploymentStep(
            id=str(uuid.uuid4()),
            deployment_id=deployment_id,
            position=(last if last is not None else -1) + 1,
            kind=kind,
            params=dumps(params),
            status="pending",
            attempts=0,
        )
        self.db.add(row)
        self.db.flush()

        return row

    def cancel_pending(self, deployment_id: str) -> None:
        moment = now()

        for step in self.steps(deployment_id):
            if step.status in ("pending", "waiting"):
                step.status = "cancelled"
                step.finished_at = moment

    def held(self, app_id: str, stage: str) -> Deployment | None:
        """A deployment of the app run step by step that still holds `stage`: running, paused, waiting for approval or rolling back."""
        return self.db.scalar(
            select(Deployment)
            .where(
                Deployment.app_id == app_id,
                Deployment.stage == stage,
                Deployment.status.in_(HELD),
                exists().where(DeploymentStep.deployment_id == Deployment.id),
            )
            .limit(1)
        )

    def event(
        self,
        deployment: Deployment,
        kind: str,
        title: str,
        detail: str | None = None,
        actor: str | None = None,
    ) -> DeploymentEvent:
        row = DeploymentEvent(
            id=str(uuid.uuid4()),
            deployment_id=deployment.id,
            app_id=deployment.app_id,
            kind=kind,
            title=title,
            detail=detail,
            actor=actor,
            at=now(),
        )
        self.db.add(row)
        self.db.flush()

        return row

    def events(self, deployment_id: str) -> list[DeploymentEvent]:
        return list(
            self.db.scalars(
                select(DeploymentEvent)
                .where(DeploymentEvent.deployment_id == deployment_id)
                .order_by(DeploymentEvent.at)
            )
        )
