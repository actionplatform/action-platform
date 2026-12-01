"""App › Activity › Back-merge: after the stable branch moves, a `chore/sync-<main>-<ref>` branch cut from it and a pull request into develop. In auto mode the platform merges it once the merge plan passes, checking again on a timer and on CI events instead of waiting inside a job; a conflict, a failed gate or manual mode leaves it open and pending with the reason."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any

from action_platform.abc.source_host import (
    CreatesBranches,
    MergesPullRequests,
    ReadsRepository,
)
from action_platform.core.context import Context
from action_platform.core.exception import ActionPlatformError, ConfigError
from action_platform.core.files import CONFIG_FILE
from action_platform.core.flow import gitflow
from action_platform.core.flow.sync import Survey, listed, stable_of
from action_platform.providers.source import build_source_host
from app.core.db.database import Database
from app.core.db.models import App, BackMerge, Organization, Project
from app.core.shared.clock import now
from app.core.shared.urls import GitUrl
from app.repositories.activity import ACTIVE, BackMerges, missing_of
from app.repositories.base import row_of
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.organization.organizations import OrganizationsReads
from app.repositories.projects import ProjectsRepository
from app.repositories.workspace.registry import Registry
from app.schemas import SourceCredentials
from app.services.activity.merge import MergeService
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import SCHEDULED, USER
from app.services.workspace.develop_sync import survey
from app.services.workspace.host import host_refs

log = logging.getLogger(__name__)

OPEN, CHECK = "open", "check"
CHECK_EVERY = timedelta(minutes=2)
PENDING_EVERY = timedelta(minutes=10)
NO_CHECK_WAIT = timedelta(minutes=15)
CI_WAIT = timedelta(hours=6)
CONFLICT = "conflict"
HostFactory = Callable[[SourceCredentials, str], Any]


def build_host(credentials: SourceCredentials, repo: str) -> Any:
    try:
        return build_source_host(
            credentials.kind,
            repo,
            base_url=credentials.base_url,
            token=credentials.token,
            username=credentials.username,
        )
    except ConfigError as e:
        raise ActionPlatformError(str(e)) from e


@dataclass
class Where:
    app: App
    organization_id: str
    registry_id: str
    repo: str
    url: str
    credentials: SourceCredentials
    mode: str


def view(row: BackMerge | None) -> dict[str, Any] | None:
    if row is None:
        return None

    return {
        "id": row.id,
        "status": row.status,
        "mode": row.mode,
        "trigger": row.trigger,
        "stable": row.stable,
        "ref": row.ref,
        "branch": row.branch,
        "reason": row.reason,
        "missing": missing_of(row),
        "pr_number": row.pr_number,
        "pr_url": row.pr_url,
        "merge_sha": row.merge_sha,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


class BackMergeService:
    def __init__(
        self,
        database: Database,
        sealer: Any,
        registry: Registry,
        queue: Any = None,
        configs: ConfigStore | None = None,
        hosts: HostFactory | None = None,
    ) -> None:
        self.database = database
        self.sealer = sealer
        self.registry = registry
        self.queue = queue
        self.configs = configs or ConfigStore(database)
        self.hosts = hosts or build_host

    def after_stable(
        self,
        organization_id: str | None,
        app_id: str | None,
        base: str,
        ref: str,
        trigger: str,
        user_id: str | None = None,
    ) -> str | None:
        """Queue the back-merge once `base` (a stable branch) moved to `ref`; nothing for any other branch."""
        if (
            not organization_id
            or not app_id
            or base not in gitflow.STABLE
            or self.queue is None
        ):
            return None

        return self.enqueue(organization_id, app_id, ref, trigger, user_id, SCHEDULED)

    def enqueue(
        self,
        organization_id: str,
        app_id: str,
        ref: str,
        trigger: str,
        user_id: str | None = None,
        priority: int = USER,
    ) -> str:
        job = self.queue.enqueue(
            Kind.BACK_MERGE,
            {
                "phase": OPEN,
                "organization_id": organization_id,
                "app_id": app_id,
                "ref": ref,
                "trigger": trigger,
                "user_id": user_id,
            },
            organization_id=organization_id,
            app_id=app_id,
            dedupe_key=f"{OPEN}:{app_id}",
            priority=priority,
        )

        return job.id

    def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        if payload.get("phase") == CHECK:
            return self.check(payload["id"])

        return self.open(payload)

    def where(self, app_id: str) -> Where:
        with self.database.session() as db:
            app = db.get(App, app_id)

            if app is None:
                raise ActionPlatformError(f"no app {app_id}")

            project = row_of(db, Project, app.project_id)
            organization = row_of(db, Organization, project.organization_id)
            directory = IntegrationsDirectory(db, self.sealer)
            creds = directory.writer_for_app(organization.id, app)
            mode = OrganizationsReads(db).back_merge_of(organization.id)
            db.expunge(app)

        entry = self.registry.get(app.registry_id)
        repo = GitUrl(entry.url).path if entry.url else ""

        if creds is None or not repo or not entry.url:
            raise ActionPlatformError(
                "the app has no connected code host the platform can open a pull request on"
            )

        return Where(
            app,
            organization.id,
            app.registry_id,
            repo,
            entry.url,
            SourceCredentials(**creds.as_dict()),
            mode,
        )

    def preview(self, app_id: str) -> dict[str, Any]:
        """What Sync develop would do, without a clone: the stable branch, the commits the host's compare shows on it and not on develop (merge commits left out), the branch it would open and the back-merge already open. The job decides on content and patch-id."""
        at = self.where(app_id)
        host = self.hosts(at.credentials, at.repo)
        refs = host_refs(at.url, at.credentials)
        stable = stable_of(refs.branches)
        has_develop = "develop" in refs.branches
        missing = (
            listed(host, at.repo, "develop", stable) if stable and has_develop else []
        )

        with self.database.session() as db:
            current = view(BackMerges(db).open_of(app_id))

        return {
            "stable": stable,
            "develop": has_develop,
            "mode": at.mode,
            "behind": [asdict(m) for m in missing],
            "branch": gitflow.sync_branch(stable, refs.branches[stable][:7])
            if stable
            else None,
            "open": current,
        }

    def open(self, payload: dict[str, Any]) -> dict[str, Any]:
        at = self.where(payload["app_id"])
        host = self.hosts(at.credentials, at.repo)
        refs = host_refs(at.url, at.credentials)
        stable = stable_of(refs.branches)

        if "develop" not in refs.branches or stable is None:
            return {
                "status": "skipped",
                "reason": "the repository has no develop branch",
            }

        with self.database.session() as db:
            current = BackMerges(db).open_of(at.app.id)
            current_id = current.id if current else None

        if current_id:
            BackMergeWatch(self.database, self.queue).queue_check(
                current_id, at.app.id, at.organization_id, USER
            )

            return {
                "status": "skipped",
                "reason": "a back-merge is already open; it is checked again",
                "id": current_id,
            }

        found = survey(host, at.repo, at.url, at.credentials, "develop", stable)

        if not found.missing:
            return {
                "status": "skipped",
                "reason": f"develop holds every change of {stable}",
            }

        if not isinstance(host, CreatesBranches):
            raise ActionPlatformError(
                f"the platform cannot start a branch on {at.credentials.kind}: merge {stable} into develop on the code host"
            )

        sha = refs.branches[stable]
        ref = payload.get("ref") or sha[:7]
        branch = gitflow.sync_branch(stable, ref)
        host.create_branch(branch, sha)
        pr = host.open_pr(
            Context(repo_root=Path(".")),
            base="develop",
            head=branch,
            title=f"chore: sync {stable} {ref} back into develop",
            body=self._body(stable, ref, found),
        )
        status, reason, next_at = self._first(at.mode, stable, branch, pr.number, found)

        with self.database.session() as db:
            row = BackMerges(db).opened(
                at.organization_id,
                at.app.id,
                {
                    "mode": at.mode,
                    "trigger": payload.get("trigger") or "",
                    "stable": stable,
                    "ref": ref,
                    "branch": branch,
                    "status": status,
                    "reason": reason,
                    "pr_number": pr.number,
                    "pr_url": pr.url,
                    "head_sha": sha,
                    "user_id": payload.get("user_id"),
                    "waiting_since": now(),
                    "next_check_at": next_at,
                },
                [asdict(m) for m in found.missing],
            )
            db.commit()
            result = {"status": status, "id": row.id, "pr_number": pr.number}

        return {**result, **({"reason": reason} if reason else {})}

    def _first(
        self, mode: str, stable: str, branch: str, number: int, found: Survey
    ) -> tuple[str, str | None, Any]:
        if found.conflicts:
            return (
                "pending",
                f"{CONFLICT} on {', '.join(found.conflicts[:10])}: merge {stable} into {branch} by hand and push",
                now() + PENDING_EVERY,
            )

        if mode == "manual":
            return (
                "pending",
                f"manual mode: review and merge #{number}",
                now() + PENDING_EVERY,
            )

        return "waiting", None, now() + CHECK_EVERY

    @staticmethod
    def _body(stable: str, ref: str, found: Survey) -> str:
        lines = [
            f"Brings `{stable}` ({ref}) back into `develop`: a release cut from `develop` without these changes would undo them.",
            "",
            *(f"- {m.sha[:7]} {m.subject}" for m in found.missing[:50]),
        ]

        if len(found.missing) > 50:
            lines.append(f"- … and {len(found.missing) - 50} more")

        if found.conflicts:
            lines += [
                "",
                f"Conflicts on: {', '.join(found.conflicts)}. Merge `{stable}` into this branch by hand, resolve them and push.",
            ]

        return "\n".join(lines)

    def check(self, id: str) -> dict[str, Any]:
        with self.database.session() as db:
            row = BackMerges(db).get(id)

            if row is not None:
                db.expunge(row)

        if row is None or row.status not in ACTIVE:
            return {"status": "skipped", "id": id}

        at = self.where(row.app_id)
        host = self.hosts(at.credentials, at.repo)

        if not isinstance(host, MergesPullRequests):
            return self._set(
                row,
                "failed",
                f"the platform cannot read pull requests on {at.credentials.kind}",
            )

        pr = host.pull_request(at.repo, row.pr_number or 0)

        if pr.state == "merged":
            return self._set(row, "merged", f"#{pr.number} was merged", next_at=None)

        if pr.state == "closed":
            return self._set(row, "closed", f"#{pr.number} was closed", next_at=None)

        if (row.reason or "").startswith(CONFLICT) and pr.sha == row.head_sha:
            return self._set(row, "pending", row.reason, next_at=now() + PENDING_EVERY)

        if row.mode == "manual":
            return self._set(
                row, "pending", f"manual mode: review and merge #{pr.number}"
            )

        if pr.sha != row.head_sha:
            row.waiting_since = now()
            self._change(row.id, waiting_since=row.waiting_since, head_sha=pr.sha)

        waited = now() - (row.waiting_since or now())
        ci_required = self._ci_required(at, pr.base)

        if pr.checks == "pending" or (
            pr.checks is None and ci_required and waited < NO_CHECK_WAIT
        ):
            if waited >= CI_WAIT:
                return self._set(
                    row,
                    "pending",
                    f"CI did not finish on {pr.sha[:12]} within {int(CI_WAIT.total_seconds() // 3600)} hours",
                )

            return self._set(row, "waiting", None, next_at=now() + CHECK_EVERY)

        merging = MergeService(self.registry, self.configs)

        try:
            plan, merger, repo = merging.plan(at.registry_id, pr.number, at.credentials)
        except ActionPlatformError as e:
            return self._set(row, "pending", str(e))

        if not plan.ok:
            return self._set(row, "pending", "; ".join(plan.problems))

        try:
            ref = merger.merge_pull_request(repo, plan.number, plan.method, plan.sha)
        except ActionPlatformError as e:
            return self._set(row, "pending", f"the code host refused the merge: {e}")

        return self._set(
            row,
            "merged",
            f"#{pr.number} merged into develop",
            next_at=None,
            merge_sha=ref.sha if ref else None,
        )

    def _ci_required(self, at: Where, base: str) -> bool:
        host = self.hosts(at.credentials, at.repo)

        try:
            text = (
                host.file(at.repo, base, CONFIG_FILE)
                if isinstance(host, ReadsRepository)
                else None
            )

            return self.configs.config_text(at.registry_id, text).ci_required
        except (ActionPlatformError, ValueError):
            return True

    def _set(
        self,
        row: BackMerge,
        status: str,
        reason: str | None,
        next_at: Any = "pending",
        merge_sha: str | None = None,
    ) -> dict[str, Any]:
        if next_at == "pending":
            next_at = now() + PENDING_EVERY

        fields: dict[str, Any] = {
            "status": status,
            "reason": reason,
            "next_check_at": next_at,
            "updated_at": now(),
        }

        if merge_sha:
            fields["merge_sha"] = merge_sha

        self._change(row.id, **fields)

        return {
            "status": status,
            "id": row.id,
            **({"reason": reason} if reason else {}),
        }

    def _change(self, id: str, **fields: Any) -> None:
        with self.database.session() as db:
            BackMerges(db).change(id, **fields)
            db.commit()

    def current(self, app_id: str) -> dict[str, Any] | None:
        with self.database.session() as db:
            return view(BackMerges(db).latest(app_id))


def pending_note(database: Database, registry_id: str) -> str:
    """What a release refused for a develop behind the stable branch is told when a back-merge is already open; empty otherwise."""
    with database.session() as db:
        app = ProjectsRepository(db).app_of_registry(registry_id)
        row = BackMerges(db).open_of(app.id) if app is not None else None

        if row is None:
            return ""

        return f"The back-merge pull request #{row.pr_number} ({row.pr_url}) brings them; it is {row.status}{': ' + row.reason if row.reason else ''}. Merge it, then release."


class BackMergeWatch:
    """When an open back-merge is checked again: with the scheduled sync once its next check came, and at once on a CI or pull request event for its app."""

    def __init__(self, database: Database, queue: Any) -> None:
        self.database = database
        self.queue = queue

    def queue_check(
        self, id: str, app_id: str, organization_id: str, priority: int = SCHEDULED
    ) -> str | None:
        if self.queue is None:
            return None

        job = self.queue.enqueue(
            Kind.BACK_MERGE,
            {
                "phase": CHECK,
                "id": id,
                "app_id": app_id,
                "organization_id": organization_id,
            },
            organization_id=organization_id,
            app_id=app_id,
            dedupe_key=f"{CHECK}:{id}",
            priority=priority,
        )

        return job.id

    def sweep(self) -> int:
        """Queue a check of each back-merge whose next check came."""
        with self.database.session() as db:
            due = [
                (r.id, r.app_id, r.organization_id) for r in BackMerges(db).due(now())
            ]

        for id, app_id, organization_id in due:
            self.queue_check(id, app_id, organization_id)

        return len(due)

    def delivered(self, event: str, app_ids: list[str]) -> int:
        """A CI or pull request event reached `app_ids`: check their open back-merges now."""
        if event not in EVENTS or not app_ids:
            return 0

        with self.database.session() as db:
            rows = [
                (r.id, r.app_id, r.organization_id)
                for r in BackMerges(db).active_of(app_ids)
            ]

        for id, app_id, organization_id in rows:
            self.queue_check(id, app_id, organization_id, USER)

        return len(rows)


EVENTS = {
    "workflow_run",
    "check_suite",
    "check_run",
    "status",
    "pull_request",
    "pull_request_review",
    "Pipeline Hook",
    "Merge Request Hook",
}


__all__ = [
    "CHECK",
    "EVENTS",
    "OPEN",
    "BackMergeService",
    "BackMergeWatch",
    "view",
]
