"""Starting a change run on an app's pending changes, reading how it stands, and the manual merge of the pull request it opened."""

from __future__ import annotations

import uuid
from typing import Any

from action_platform.core.flow import gitflow
from app.core.db import DbSession
from app.core.db.models import App, ChangeRun
from app.core.errors import Conflict, Invalid, NotFound
from app.core.shared.clock import now
from app.modules.governance import ApprovalRequests
from app.repositories.configuration.change_runs import (
    ChangeRuns,
    events_of,
    files_of,
)
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.organization import OrganizationsReads
from app.repositories.workspace.registry import Registry
from app.schemas import MergeRequest
from app.services.activity import MergeService
from app.services.configuration.change_flow import (
    AUTOMATIC,
    MANUAL,
    START,
    ChangeFlow,
    queue_check,
)
from app.services.configuration.service import ConfigurationService
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import USER
from app.services.scopes import ScopesService

MERGEABLE = ("open", "blocked")


def run_view(row: ChangeRun) -> dict[str, Any]:
    return {
        "id": row.id,
        "mode": row.mode,
        "status": row.status,
        "reason": row.reason,
        "title": row.title,
        "overlay": row.overlay,
        "files": files_of(row),
        "base": row.base,
        "branch": row.branch,
        "head_sha": row.head_sha,
        "merge_sha": row.merge_sha,
        "issue": (
            {"number": row.issue_number, "url": row.issue_url or ""}
            if row.issue_number
            else None
        ),
        "pull_request": (
            {"number": row.pr_number, "url": row.pr_url or ""}
            if row.pr_number
            else None
        ),
        "release": row.release,
        "scope": row.scope,
        "release_tag": row.release_tag,
        "release_job": row.release_job_id,
        "deploy_job": row.deploy_job_id,
        "mergeable": row.status in MERGEABLE and row.pr_number is not None,
        "events": events_of(row),
        "created_at": row.created_at,
        "finished_at": row.finished_at,
    }


class ChangeRunService:
    def __init__(
        self,
        db: DbSession,
        database: Any,
        sealer: Any,
        registry: Registry,
        queue: Any,
        configs: ConfigStore | None = None,
    ) -> None:
        self.db = db
        self.database = database
        self.sealer = sealer
        self.registry = registry
        self.queue = queue
        self.configs = configs or ConfigStore(database)

    def default_mode(self, organization_id: str) -> str:
        return OrganizationsReads(self.db).change_flow_of(organization_id)

    def mode_of(self, organization_id: str, mode: str | None) -> str:
        return mode or self.default_mode(organization_id)

    def check(
        self, app: App, mode: str, release: bool, scope: str | None
    ) -> ChangeRun | None:
        """The run of `app` that has not ended, if any; else refuse what a new run could not do."""
        active = ChangeRuns(self.db).active(app.id)

        if active is not None:
            return active

        if mode not in (AUTOMATIC, MANUAL):
            raise Invalid("mode is automatic or manual")

        if release and mode != AUTOMATIC:
            raise Invalid(
                "a release after the merge is part of the automatic flow: in manual mode release from the Releases page once the pull request is merged"
            )

        if scope and not release:
            raise Invalid(
                "a deploy ships the release the run cuts: ask for the release too"
            )

        if scope and scope not in ScopesService(self.db, self.configs).names(app):
            raise Invalid(f"{app.name} has no scope {scope}")

        return None

    def start(
        self,
        organization_id: str,
        app: App,
        user_id: str | None,
        mode: str,
        overlay: str | None,
        release: bool,
        scope: str | None,
        title: str | None = None,
    ) -> ChangeRun:
        """A run on what `app` has pending, the platform.toml mirror included when it differs from what the platform keeps; `title` names it, else the overlay does."""
        config = ConfigurationService(self.registry, self.configs)

        if not config.manifest(app.registry_id).get("mirrored"):
            config.export_manifest(app.registry_id)

        files = self.registry.drafts.files(app.registry_id)

        if not files:
            raise Conflict(f"{app.name} has no pending change to commit")

        deleted = sorted(p for p, text in files.items() if text is None)

        if deleted:
            raise Invalid(
                "the pending changes delete "
                + ", ".join(deleted)
                + ": the platform commits through the code host's API, which writes files but deletes none; use Commit changes"
            )

        run_id = str(uuid.uuid4())
        row = ChangeRuns(self.db).create(
            run_id,
            organization_id,
            app.id,
            user_id,
            mode,
            overlay,
            title
            or (
                f"Apply the {overlay} deploy overlay"
                if overlay
                else "Commit the pending changes"
            ),
            sorted(files),
            release,
            scope,
        )
        self.db.commit()
        self.queue.enqueue(
            Kind.CHANGE_RUN,
            {
                "phase": START,
                "run_id": run_id,
                "organization_id": organization_id,
                "app_id": app.id,
            },
            organization_id=organization_id,
            app_id=app.id,
            dedupe_key=f"{START}:{run_id}",
            priority=USER,
        )

        return row

    def get(self, app: App, run_id: str) -> ChangeRun:
        row = ChangeRuns(self.db).of_app(app.id, run_id)

        if row is None:
            raise NotFound("no such change run")

        return row

    def recent(self, app: App, limit: int = 10) -> list[ChangeRun]:
        return ChangeRuns(self.db).recent(app.id, limit)

    def merge(self, app: App, run_id: str, dry_run: bool) -> dict[str, Any]:
        """The merge plan of the run's pull request; without `dry_run`, the merge through MergeService once the plan is ok, which ends the run."""
        row = self.get(app, run_id)

        if row.pr_number is None:
            raise Conflict("the run has opened no pull request yet")

        if row.status not in MERGEABLE:
            raise Conflict(
                f"the run is {row.status.replace('_', ' ')}: it merges by itself or stops with the reason"
            )

        flow = ChangeFlow(
            self.database, self.sealer, self.registry, self.queue, self.configs
        )
        target = flow.target(app.id)

        if (
            not dry_run
            and row.base in gitflow.STABLE
            and ApprovalRequests(self.database, self.queue).holds(
                target.organization_id, app.project_id, "merge"
            )
        ):
            raise Conflict(
                f"the approval policy holds merges into {row.base}: merge #{row.pr_number} as a pull request, which opens the request"
            )

        result = MergeService(self.registry, self.configs).merge(
            app.registry_id,
            MergeRequest(
                number=row.pr_number, dry_run=dry_run, credentials=target.credentials
            ),
        )

        if not dry_run:
            runs = ChangeRuns(self.db)
            runs.update(
                run_id,
                "merged",
                f"#{row.pr_number}",
                merge_sha=result.get("merge_sha") or "",
            )
            runs.end(run_id, "done", f"#{row.pr_number} is merged")
            self.db.commit()
            flow.refresh(target)

        return result


class ChangeRunWatch:
    """When a run waiting on CI, a release or a deploy is checked again: with the scheduled sweep for the runs whose turn came, and at once for a CI event of their app."""

    def __init__(self, database: Any, queue: Any) -> None:
        self.database = database
        self.queue = queue

    def sweep(self) -> int:
        with self.database.session() as s:
            due = ChangeRuns(s).due(now())

            for row in due:
                s.expunge(row)

        for row in due:
            queue_check(self.queue, row)

        return len(due)

    def delivered(self, app_ids: list[str]) -> int:
        if not app_ids:
            return 0

        with self.database.session() as s:
            waiting = ChangeRuns(s).waiting_ci_of(app_ids)

            for row in waiting:
                s.expunge(row)

        for row in waiting:
            queue_check(self.queue, row, USER)

        return len(waiting)


__all__ = ["ChangeRunService", "ChangeRunWatch", "run_view"]
