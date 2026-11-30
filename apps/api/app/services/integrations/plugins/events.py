"""The organization's approval events, handed to the bundled plugins that take them: one queued delivery per plugin and destination, retried by the job queue with backoff."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from action_platform.core.exception import ActionPlatformError
from action_platform.plugins import registry
from app.core.auth.crypto import Sealer
from app.core.db.database import Database
from app.repositories.jobs import JobStore
from app.services.integrations.plugins.connections import (
    PLATFORM,
    SharedConnections,
)
from app.services.integrations.plugins.options import DbOptions
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import JobQueue

log = logging.getLogger(__name__)

OWN_ONLY = SharedConnections()


def own_options(
    database: Database, slug: str, organization_id: str, sealer: Sealer | None
) -> DbOptions:
    """The organization's own options for the plugin, never the platform's, whatever `AP_PLATFORM_CONNECTIONS` grants."""
    if organization_id == PLATFORM:
        raise ActionPlatformError("a plugin event needs its organization")

    return DbOptions(database, slug, organization_id, sealer, OWN_ONLY)


class PluginEvents:
    def __init__(
        self, database: Database, queue: JobQueue, sealer: Sealer | None
    ) -> None:
        self.database = database
        self.queue = queue
        self.sealer = sealer

    def emit(self, organization_id: str, event: Mapping[str, Any]) -> int:
        """Queue `event` for every listening plugin whose options route it, once per route even when the event is handed over again. A plugin that fails to route is logged and skipped."""
        queued = 0

        if organization_id == PLATFORM:
            return queued

        for row in registry.installed().listeners():
            options = own_options(self.database, row.slug, organization_id, self.sealer)

            try:
                routes = row.plugin.routes(event, options)
            except Exception as e:
                log.warning("plugin %s.routes failed: %s", row.slug, e)

                continue

            for route in dict.fromkeys(routes):
                key = f"{event.get('id')}:{row.slug}:{route}"

                if self._queued(key):
                    continue

                self.queue.enqueue(
                    Kind.PLUGIN_EVENT,
                    {
                        "organization_id": organization_id,
                        "plugin": row.slug,
                        "route": route,
                        "event": dict(event),
                    },
                    organization_id=organization_id,
                    dedupe_key=key,
                )
                queued += 1

        return queued

    def _queued(self, key: str) -> bool:
        with self.database.session() as db:
            return bool(JobStore(db).deduped(Kind.PLUGIN_EVENT, None, key))


def deliver(
    database: Database, sealer: Sealer | None, payload: Mapping[str, Any]
) -> dict[str, Any]:
    """One queued delivery: the plugin sends the event to its route with the organization's own options, secrets opened. A plugin removed or switched off since is a refusal, not a retry."""
    slug = str(payload.get("plugin") or "")
    plugins = registry.installed()
    row = plugins.get(slug)

    if not plugins.is_enabled(slug):
        raise ActionPlatformError(f"plugin {slug} is disabled")

    event = payload.get("event")
    event = event if isinstance(event, dict) else {}
    route = str(payload.get("route") or "")
    options = own_options(
        database, slug, str(payload.get("organization_id") or ""), sealer
    )
    row.plugin.deliver(event, route, options)

    return {"plugin": slug, "route": route, "event": event.get("kind")}
