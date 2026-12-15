"""App › Branches: each remote branch with its pull request, and the pruning of the ones a merged pull request left behind, through the code host's API and audited in the app's jobs."""

from __future__ import annotations

from dataclasses import asdict
from datetime import timedelta
from typing import Any

from action_platform.abc.source_host import (
    DeletesBranches,
    DeletesMergedHeads,
    ListsPullRequests,
    ReadsRepository,
)
from action_platform.core.exception import ActionPlatformError, ConfigError
from action_platform.core.flow import gitflow
from action_platform.core.flow.hosted import branches as hosted
from action_platform.core.release.release import STABLE_BRANCHES
from action_platform.providers.source import build_source_host
from app.core.auth.crypto import Sealer
from app.core.db.database import Database
from app.core.db.models import App
from app.core.errors import Invalid
from app.core.shared.urls import GitUrl
from app.repositories.projects import ProjectsRepository
from app.schemas.refs import OrganizationRef
from app.services.access.caller import Caller
from app.services.access.job_dispatcher import JobDispatcher
from app.services.integrations.hosts.app_credentials import HostCredentials
from app.services.integrations.hosts.credentials import FreshCredentials
from app.services.jobs import JobQueue
from app.services.jobs.kinds import Kind
from app.services.workspace.host import host_refs


class BranchesService:
    def __init__(self, database: Database, sealer: Sealer | None) -> None:
        self.database = database
        self.sealer = sealer

    def states(self, organization: OrganizationRef, app: App) -> list[dict[str, Any]]:
        """Every remote branch of the app: last commit date, pull request state, whether the tip is that pull request's head and the commits ahead of the default branch."""
        rows = self._rows(organization, app, writer=False)[2]

        return [
            {
                **asdict(row),
                "kind": gitflow.kind_of(row.name),
                "problem": gitflow.check_branch(row.name),
                "stable": row.name in STABLE_BRANCHES,
            }
            for row in rows
        ]

    def prune(
        self,
        organization: OrganizationRef,
        app: App,
        caller: Caller,
        dry_run: bool = True,
        include_closed: bool = False,
        older_than_days: int | None = None,
    ) -> dict[str, Any]:
        """The branches a merged pull request left behind (and, with `include_closed`, those of closed ones), each with why; deleted, and audited in the app's jobs, only when not `dry_run`."""
        host, _, rows = self._rows(organization, app, writer=not dry_run)
        older = None if older_than_days is None else timedelta(days=older_than_days)
        blocked = self._blocked(host, hosted.plan(rows, include_closed, older))
        found = hosted.plan(rows, include_closed, older, blocked=blocked)
        answer: dict[str, Any] = {
            "app_id": app.id,
            "app": app.name,
            "branches": [asdict(item) for item in found],
            "deleted": [],
            "failed": {},
            "error": None,
        }

        if dry_run:
            return answer

        if not isinstance(host, DeletesBranches):
            raise Invalid("this app's code host cannot delete a branch")

        for item in found:
            try:
                host.delete_branch(item.branch)
            except ActionPlatformError as e:
                answer["failed"][item.branch] = str(e)

                continue

            answer["deleted"].append(item.branch)

        JobDispatcher(JobQueue(self.database)).audit(
            organization,
            app,
            caller,
            Kind.BRANCHES_PRUNE,
            f"projects/{app.project_id}/apps/{app.id}/branches/prune",
            "POST",
            {
                "include_closed": include_closed,
                "older_than_days": older_than_days,
            },
            {"deleted": answer["deleted"], "failed": answer["failed"]},
        )

        return answer

    @staticmethod
    def _blocked(host: Any, items: list[hosted.PruneItem]) -> frozenset[str]:
        if not isinstance(host, DeletesMergedHeads):
            return frozenset()

        return frozenset(i.branch for i in items if host.blocks_deletion(i.branch))

    def _rows(
        self, organization: OrganizationRef, app: App, writer: bool
    ) -> tuple[Any, str, list[hosted.BranchState]]:
        with self.database.session() as db:
            url = ProjectsRepository(db).repository_url(app)
            credentials = HostCredentials(FreshCredentials(db, self.sealer)).for_app(
                organization.id, app, as_app=writer
            )

        repo = GitUrl(url).path

        if not url or not repo or credentials is None or not credentials.token:
            raise Invalid(
                f"{app.name} has no code host credentials: connect its host under Settings › Hosts"
            )

        try:
            host = build_source_host(
                credentials.kind,
                repo,
                base_url=credentials.base_url,
                token=credentials.token,
                username=credentials.username,
            )
        except ConfigError as e:
            raise Invalid(str(e)) from e

        if not (
            isinstance(host, ReadsRepository) and isinstance(host, ListsPullRequests)
        ):
            raise Invalid(
                f"the platform cannot read the branches of {credentials.kind}"
            )

        try:
            refs = host_refs(url, credentials)
            rows = hosted.states(host, repo, refs, host.pull_requests(repo))
        except ActionPlatformError as e:
            raise Invalid(str(e)) from e

        return host, repo, rows
