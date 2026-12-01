"""The periodic sweep: every enforced app gets a `protection` job that reads its host and puts the policy back when it drifted; the sweep schedules the next one."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from action_platform.core.exception import ConfigError
from action_platform.core.flow.protection import ProtectionSpec
from app.core.db.database import Database
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.protection import ProtectionStore
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import SCHEDULED

SWEEP_EVERY = timedelta(hours=1)


class ProtectionSweep:
    def __init__(self, database: Database, queue: Any) -> None:
        self.database = database
        self.queue = queue
        self.configs = ConfigStore(database)

    def schedule(self, after: timedelta = SWEEP_EVERY) -> None:
        """Queue the next sweep unless one is already waiting."""
        self.queue.enqueue_next(Kind.PROTECTION_SWEEP, after, SCHEDULED)

    def run(self) -> dict[str, int]:
        self.schedule()
        queued = 0

        with self.database.session() as db:
            store = ProtectionStore(db)
            apps = store.apps()
            defaults = {org: store.default(org) for org in {o for o, _ in apps}}
            wanted = [
                (org, app.id, app.registry_id)
                for org, app in apps
                if self._enforced(app.registry_id, defaults[org])
            ]

        for org, app_id, registry_id in wanted:
            self.queue.enqueue(
                Kind.PROTECTION,
                reconcile_payload(org, app_id, registry_id),
                organization_id=org,
                app_id=app_id,
                dedupe_key="reconcile",
                priority=SCHEDULED,
            )
            queued += 1

        return {"apps": queued}

    def added(self, organization_id: str, apps: list[tuple[str, str]]) -> list[str]:
        """Queue the apply job of every app just brought in, `(app_id, registry_id)`, whose rules resolve to enforced."""
        with self.database.session() as db:
            default = ProtectionStore(db).default(organization_id)

        return [
            queue_apply(self.queue, organization_id, app_id, registry_id)
            for app_id, registry_id in apps
            if self._enforced(registry_id, default)
        ]

    def _enforced(self, registry_id: str, default: bool) -> bool:
        try:
            spec = ProtectionSpec.parse(
                (self.configs.get(registry_id) or {}).get("gitflow")
            )
        except ConfigError:
            return False

        return spec.resolved(default)


def reconcile_payload(
    organization_id: str, app_id: str, registry_id: str, action: str = "reconcile"
) -> dict[str, Any]:
    return {
        "organization_id": organization_id,
        "app_id": app_id,
        "registry_id": registry_id,
        "method": "POST",
        "path": f"apps/{registry_id}/protection",
        "body": {"action": action},
    }


def queue_apply(
    queue: Any,
    organization_id: str,
    app_id: str,
    registry_id: str,
    actor: str = "platform",
) -> str:
    return queue.enqueue(
        Kind.PROTECTION,
        {
            **reconcile_payload(organization_id, app_id, registry_id, "apply"),
            "actor": actor,
        },
        organization_id=organization_id,
        app_id=app_id,
        dedupe_key="apply",
    ).id
