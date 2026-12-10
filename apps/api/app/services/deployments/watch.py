"""Deployments an observed pipeline is still running: their app's pipelines are read again on every sweep until the run ends."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from app.core.db.database import Database
from app.core.shared.clock import now
from app.repositories.deployments import DeploymentRows
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import LOWEST

WATCH_FOR = timedelta(days=1)
NOT_OBSERVED = ("platform", "manual")


def payload_of(organization_id: str, app_id: str, registry_id: str) -> dict[str, Any]:
    return {
        "registry_id": registry_id,
        "organization_id": organization_id,
        "app_id": app_id,
        "user_id": None,
    }


class DeploymentWatch:
    def __init__(self, database: Database, queue: Any) -> None:
        self.database = database
        self.queue = queue

    def sweep(self) -> int:
        """One `deployments_sync` job per app with an observed deployment queued or running for less than `WATCH_FOR`."""
        with self.database.session() as s:
            due = DeploymentRows(s).observed_in_flight(NOT_OBSERVED, now() - WATCH_FOR)

        for app_id, registry_id, organization_id in due:
            self.queue.enqueue(
                Kind.DEPLOYMENTS_SYNC,
                payload_of(organization_id, app_id, registry_id),
                organization_id=organization_id,
                app_id=app_id,
                dedupe_key="deployments_sync",
                priority=LOWEST,
            )

        return len(due)


__all__ = ["DeploymentWatch"]
