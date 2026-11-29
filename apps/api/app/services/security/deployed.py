"""A scan queued when a deployment succeeds, so the release the scope runs now is read and a fix that reached it counts as fixed."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from sqlalchemy import event, inspect

from app.core.db.database import Database
from app.core.db.models import App, Deployment, Project
from app.core.db.models.deployments import SHIPPED_STATUSES
from app.core.shared.clock import now
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import JobQueue
from app.services.security.sweep import scan_payload

KEY = "ap_security_deployed"
AFTER = timedelta(seconds=5)
log = logging.getLogger(__name__)


def deployed_apps(session: Any) -> set[str]:
    """The apps whose deployment entered a shipped status in what `session` is flushing."""
    found = set()

    for row in [*session.new, *session.dirty]:
        if (
            not isinstance(row, Deployment)
            or row.status not in SHIPPED_STATUSES
            or not row.stage
        ):
            continue

        if row in session.new or inspect(row).attrs.status.history.has_changes():
            found.add(row.app_id)

    return found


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
    def collect(session: Any, _: Any) -> None:
        found = deployed_apps(session)

        if found:
            session.info.setdefault(KEY, set()).update(found)

    def committed(session: Any) -> None:
        found = session.info.pop(KEY, None)

        if not found:
            return

        try:
            queue_after_deploy(database, found)
        except Exception:
            log.warning("no scan queued after the deploy of %s", found, exc_info=True)

    def rolled_back(session: Any) -> None:
        session.info.pop(KEY, None)

    event.listen(database.sessions, "after_flush", collect)
    event.listen(database.sessions, "after_commit", committed)
    event.listen(database.sessions, "after_rollback", rolled_back)
