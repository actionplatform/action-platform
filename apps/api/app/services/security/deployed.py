"""A scan queued when a deployment succeeds, so the release the scope runs now is read and a fix that reached it counts as fixed."""

from __future__ import annotations

import logging
import weakref
from datetime import timedelta

from app.core.db.database import Database
from app.core.db.models import App, Project
from app.core.shared.clock import now
from app.repositories.deployments.shipped import on_shipped
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import JobQueue
from app.services.security.sweep import scan_payload

AFTER = timedelta(seconds=5)
log = logging.getLogger(__name__)


def queue_after_deploy(database: Database, app_ids: set[str]) -> list[str]:
    """One scan per app, queued after any scan already running so it reads the new release."""
    queue = JobQueue(database)
    out = []

    for app_id in sorted(app_ids):
        with database.session() as s:
            app = s.get(App, app_id)
            project = s.get(Project, app.project_id) if app else None

            if app is None or project is None:
                continue

            s.expunge(app)

        out.append(
            queue.ensure(
                Kind.SECURITY_SCAN,
                scan_payload(project.organization_id, app),
                dedupe_key=Kind.SECURITY_SCAN,
                organization_id=project.organization_id,
                app_id=app.id,
                run_after=now() + AFTER,
            ).id
        )

    return out


def watch_deployments(database: Database) -> None:
    reference = weakref.ref(database)

    def scan(found: set[str]) -> None:
        live = reference()

        if live is None:
            return

        try:
            queue_after_deploy(live, found)
        except Exception:
            log.warning("no scan queued after the deploy of %s", found, exc_info=True)

    on_shipped(database.sessions, scan)
