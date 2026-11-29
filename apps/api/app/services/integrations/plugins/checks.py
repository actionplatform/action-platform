"""Whether an organization's plugin options really work: the plugin asks its service with the organization's own options and identity, and the last answer is kept for the card to show."""

from __future__ import annotations

import json
import logging
from concurrent.futures import ThreadPoolExecutor, TimeoutError as Timeout
from datetime import timedelta
from typing import Any

from sqlalchemy import select

from action_platform.abc import ConnectionCheck, Plugin
from action_platform.core.assume_role import explain
from action_platform.plugins import registry
from app.core.auth.crypto import Sealer
from app.core.db.database import Database
from app.core.db.models import Job, Organization, PluginCheck, PluginOption
from app.core.errors import NotFound
from app.core.shared.clock import now
from app.services.deployments.identity import AppIdentity
from app.services.integrations.plugins.connections import SharedConnections
from app.services.integrations.plugins.options import DbOptions, secret_keys
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import SCHEDULED, USER

log = logging.getLogger(__name__)

TIMEOUT = 45
SWEEP_EVERY = timedelta(hours=24)


def checkable(plugin: Plugin) -> bool:
    return type(plugin).check_connection is not Plugin.check_connection


def row_of(row: PluginCheck | None, slug: str) -> dict[str, Any]:
    if row is None:
        return {
            "plugin": slug,
            "status": None,
            "detail": "",
            "facts": {},
            "checked_at": None,
        }

    return {
        "plugin": slug,
        "status": row.status,
        "detail": row.detail,
        "facts": json.loads(row.facts or "{}"),
        "checked_at": row.checked_at,
    }


class ConnectionChecks:
    def __init__(
        self,
        database: Database,
        sealer: Sealer | None,
        issuer_url: str,
        policy: SharedConnections | None = None,
    ) -> None:
        self.database = database
        self.sealer = sealer
        self.identity = AppIdentity(database, sealer, issuer_url)
        self.policy = policy

    def last(self, organization_id: str, slug: str) -> dict[str, Any]:
        with self.database.session() as s:
            return row_of(s.get(PluginCheck, (organization_id, slug)), slug)

    def all(self, organization_id: str) -> list[dict[str, Any]]:
        with self.database.session() as s:
            rows = s.scalars(
                select(PluginCheck).where(
                    PluginCheck.organization_id == organization_id
                )
            ).all()

            return [row_of(r, r.plugin) for r in rows]

    def secrets(self, organization_id: str, slug: str) -> list[str]:
        """The secret values the plugin's connection uses for the organization, so a text built from its check can mask them."""
        options = DbOptions(
            self.database,
            slug,
            organization_id,
            self.sealer,
            self.policy or SharedConnections.from_settings(),
        )
        found = (options.get(key) for key in sorted(secret_keys(slug)))

        return [str(v) for v in found if v]

    def run(self, organization: Organization, slug: str) -> dict[str, Any]:
        plugins = registry.installed()

        try:
            loaded = plugins.get(slug)
        except Exception as e:
            raise NotFound(f"no plugin {slug!r} in this image") from e

        if not checkable(loaded.plugin):
            raise NotFound(f"plugin {slug!r} has no connection check")

        options = DbOptions(
            self.database,
            slug,
            organization.id,
            self.sealer,
            self.policy or SharedConnections.from_settings(),
        )
        identity = self.identity.for_organization(organization)
        answer = self._ask(plugins, slug, options, identity)

        detail = explain(
            answer.detail,
            answer.facts.get("subject", ""),
            answer.facts.get("role", ""),
            self.identity.issuer_url,
        )
        self._store(organization.id, slug, answer.status, detail, answer.facts)

        return self.last(organization.id, slug)

    def _ask(self, plugins: Any, slug: str, options: Any, identity: Any) -> Any:
        pool = ThreadPoolExecutor(max_workers=1)

        try:
            future = pool.submit(plugins.check_connection, slug, options, identity)

            try:
                return future.result(timeout=TIMEOUT) or ConnectionCheck(
                    "error", "the plugin gave no answer"
                )
            except Timeout:
                return ConnectionCheck("error", f"no answer after {TIMEOUT} seconds")
        finally:
            pool.shutdown(wait=False)

    def _store(
        self, organization_id: str, slug: str, status: str, detail: str, facts: dict
    ) -> None:
        with self.database.session() as s:
            row = s.get(PluginCheck, (organization_id, slug))

            if row is None:
                row = PluginCheck(organization_id=organization_id, plugin=slug)
                s.add(row)

            row.status = status
            row.detail = detail
            row.facts = json.dumps(facts)
            row.checked_at = now()
            s.commit()


class ConnectionSweep:
    """Once a day every organization that saved options for a checkable plugin gets a `connection_check` job; the sweep schedules the next one."""

    def __init__(self, database: Database, queue: Any) -> None:
        self.database = database
        self.queue = queue

    def schedule(self, after: timedelta = SWEEP_EVERY) -> None:
        with self.database.session() as s:
            waiting = s.scalar(
                select(Job.id).where(
                    Job.kind == Kind.CONNECTION_SWEEP, Job.status == "queued"
                )
            )

        if waiting is None:
            self.queue.enqueue(
                Kind.CONNECTION_SWEEP, {}, run_after=now() + after, priority=SCHEDULED
            )

    def run(self) -> dict[str, int]:
        self.schedule()
        wanted = {r.slug for r in registry.installed().enabled() if checkable(r.plugin)}

        with self.database.session() as s:
            pairs = set(
                s.execute(
                    select(PluginOption.organization_id, PluginOption.plugin)
                    .where(PluginOption.organization_id != "")
                    .distinct()
                ).all()
            )

        queued = 0

        for organization_id, slug in sorted(pairs):
            if slug in wanted:
                request_check(self.queue, organization_id, slug, SCHEDULED)
                queued += 1

        return {"checks": queued}


def request_check(
    queue: Any, organization_id: str, slug: str, priority: int = USER
) -> None:
    queue.enqueue(
        Kind.CONNECTION_CHECK,
        {"organization_id": organization_id, "plugin": slug},
        organization_id=organization_id,
        dedupe_key=slug,
        priority=priority,
    )
