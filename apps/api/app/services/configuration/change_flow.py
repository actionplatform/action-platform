"""A change run on the worker: the app's pending changes reach its repository through the code host's API — an issue, a commit on `chore/<issue>-<slug>` from the git-flow base, the git-flow audit and a pull request. In automatic mode the run then waits on the pull request's CI without holding a worker, merges it through MergeService and, when asked, cuts a patch release and deploys it to one scope once readiness passes. A gate that refuses stops the run at its step with the reason and leaves the pull request open."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from action_platform.abc.source_host import (
    CreatesIssues,
    MergesPullRequests,
    ReadsRepository,
    WritesRepository,
)
from action_platform.core.context import Context, Deferred
from action_platform.core.exception import ActionPlatformError, ConfigError
from action_platform.core.flow import gitflow
from action_platform.core.flow.hosted.remote_audit import audit
from action_platform.core.release.tags import join_tag
from action_platform.core.remote_view import HostView
from action_platform.providers.source import build_source_host
from action_platform.runtime.logging import emit
from app.core.db.database import Database
from app.core.db.models import App, Job, Organization, Project
from app.core.errors import ServiceError
from app.core.shared.clock import now
from app.core.shared.urls import GitUrl
from app.modules.governance import ApprovalRequests
from app.repositories.base import row_of
from app.repositories.configuration.change_runs import ChangeRuns
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.releases import ReadinessStore, ReleaseStore, verdict
from app.repositories.workspace.registry import Registry
from app.schemas import MergeRequest, SourceCredentials
from app.services.activity import MergeService
from app.services.integrations.hosts import HostCredentials
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import SCHEDULED, USER
from app.services.workspace.host import host_refs

START, CHECK = "start", "check"
AUTOMATIC, MANUAL = "automatic", "manual"
CHECK_EVERY = timedelta(minutes=2)
FOLLOW_EVERY = timedelta(minutes=1)
NO_CHECK_WAIT = timedelta(minutes=15)
CI_WAIT = timedelta(hours=6)
JOB_WAIT = timedelta(hours=2)
SLUG = re.compile(r"[^a-z0-9]+")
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


def able(host: Any) -> bool:
    """Whether a run can work on `host`: read files, open an issue and commit through its API."""
    return all(
        isinstance(host, p) for p in (ReadsRepository, WritesRepository, CreatesIssues)
    )


def slug_of(overlay: str | None) -> str:
    return SLUG.sub("-", (overlay or "platform-changes").lower()).strip("-")[:40]


def what_of(overlay: str | None) -> str:
    return (
        f"apply the {overlay} deploy overlay"
        if overlay
        else "commit the platform's pending changes"
    )


def message_of(overlay: str | None, issue: int) -> str:
    scope = "deploy" if overlay else "platform"

    return f"chore({scope}): {what_of(overlay)} (#{issue})"


def issue_text(app: App, overlay: str | None, files: list[str]) -> tuple[str, str]:
    title = f"{what_of(overlay)[0].upper()}{what_of(overlay)[1:]} on {app.name}"
    body = "\n".join(
        [
            f"The platform commits what Settings › Deploy left pending on {app.name}; its pull request closes this issue.",
            "",
            *(f"- `{p}`" for p in files),
            "",
        ]
    )

    return title, body


def pr_body(mode: str, issue: int, files: list[str], added: frozenset[str]) -> str:
    then = (
        "The platform merges it once CI is green, the reviews it needs are in and git-flow passes; a gate that refuses stops it here and it stays open."
        if mode == AUTOMATIC
        else "Merge it from the app's page once its merge plan is ok."
    )
    lines = [
        f"Closes #{issue}",
        "",
        "## Changes",
        "",
        *(f"- `{p}`{' (new)' if p in added else ''}" for p in files),
        "",
        then,
    ]

    return "\n".join(lines) + "\n"


def base_of(refs: Any, default: str) -> str:
    """The branch a `chore/` branch starts from and its pull request targets: develop when the repository has one, else the default branch."""
    main = default or refs.default_branch or "main"
    allowed = gitflow.current().allowed_targets(
        "chore/0", main, "develop" in refs.branches
    )

    return "develop" if "develop" in allowed else main


@dataclass(frozen=True)
class Target:
    app: App
    organization_id: str
    registry_id: str
    repo: str
    url: str
    branch: str
    credentials: SourceCredentials


class ChangeFlow:
    def __init__(
        self,
        database: Database,
        sealer: Any,
        registry: Registry,
        queue: Any,
        configs: ConfigStore | None = None,
        hosts: HostFactory = build_host,
    ) -> None:
        self.database = database
        self.sealer = sealer
        self.registry = registry
        self.queue = queue
        self.configs = configs or ConfigStore(database)
        self.hosts = hosts

    def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        run_id = payload["run_id"]

        try:
            if payload.get("phase") == CHECK:
                return self.check(run_id)

            return self.start(run_id)
        except Exception as e:
            reason = str(e) or type(e).__name__
            self._runs(lambda r: r.end(run_id, "failed", reason))

            if isinstance(e, ActionPlatformError):
                return {"status": "failed", "run_id": run_id, "reason": reason}

            raise

    def start(self, run_id: str) -> dict[str, Any]:
        row = self._row(run_id)

        if row is None or row.status != "queued":
            return {"status": "skipped", "run_id": run_id}

        target = self.target(row.app_id)
        host = self.hosts(target.credentials, target.repo)

        if not able(host):
            return self._end(
                run_id,
                "failed",
                f"the platform commits through the code host's API, which it does not do on {target.credentials.kind}: use Commit changes",
            )

        files = self.registry.drafts.files(target.registry_id)
        deleted = sorted(p for p, text in files.items() if text is None)

        if not files:
            return self._end(run_id, "failed", "nothing to commit")

        if deleted:
            return self._end(
                run_id,
                "failed",
                "the pending changes delete "
                + ", ".join(deleted)
                + ": the code host's API writes files but deletes none; use Commit changes",
            )

        refs = host_refs(target.url, target.credentials)
        base = base_of(refs, target.branch)
        base_sha = refs.branches.get(base) or ""

        if not base_sha:
            return self._end(
                run_id, "failed", f"{target.app.name} has no branch {base}"
            )

        paths = sorted(files)
        self._runs(
            lambda r: r.update(
                run_id, status="running", base=base, files=json.dumps(paths)
            )
        )
        title, text = issue_text(target.app, row.overlay, paths)
        issue = host.create_issue(target.repo, title, text)
        branch = f"chore/{issue.number}-{slug_of(row.overlay)}"
        message = message_of(row.overlay, issue.number)
        self._runs(
            lambda r: r.update(
                run_id,
                "issue",
                f"#{issue.number}",
                issue_number=issue.number,
                issue_url=issue.url,
                branch=branch,
            )
        )
        emit(f"opened issue #{issue.number}")
        problems = [
            p
            for p in (gitflow.check_branch(branch), gitflow.check_commit(message))
            if p
        ]

        if problems:
            return self._end(
                run_id, "failed", "git-flow refuses: " + "; ".join(problems)
            )

        added = frozenset(
            p for p in paths if host.file(target.repo, base_sha, p) is None
        )
        head = host.commit_files(
            branch,
            base_sha,
            message,
            {p: files[p] or "" for p in paths},
            added=added,
            create=True,
        )
        self._runs(lambda r: r.update(run_id, "branch", f"{branch} from {base}"))
        self._runs(lambda r: r.update(run_id, "commit", head[:12], head_sha=head))
        self.registry.drafts.clear(target.registry_id)
        emit(f"committed {len(paths)} file(s) on {branch}")
        report = audit(host, target.repo, branch, refs, [])

        if report.problems:
            return self._end(
                run_id,
                "failed",
                "the git-flow audit fails: " + "; ".join(report.problems),
            )

        pr = self._open(
            host,
            target.repo,
            base,
            branch,
            head,
            message,
            pr_body(row.mode, issue.number, paths, added),
        )
        self._runs(
            lambda r: r.update(
                run_id,
                "pull_request",
                f"#{pr.number}",
                pr_number=pr.number,
                pr_url=pr.url,
            )
        )
        emit(f"opened {pr.url}")
        self.refresh(target)

        if row.mode == MANUAL:
            return self._end(
                run_id,
                "open",
                f"#{pr.number} is open: merge it once its merge plan is ok",
                step="pull_request_open",
            )

        if not self.configs.config_of(target.registry_id).ci_required:
            return self._merge(run_id, target)

        self._runs(
            lambda r: r.wait(run_id, "waiting_ci", now() + CHECK_EVERY, "ci", head[:12])
        )

        return {"status": "waiting_ci", "run_id": run_id, "pull_request": pr.number}

    def check(self, run_id: str) -> dict[str, Any]:
        row = self._row(run_id)

        if row is None or row.status not in ("waiting_ci", "releasing", "deploying"):
            return {"status": "skipped", "run_id": run_id}

        if row.status == "releasing":
            return self._ready(run_id) if row.release_tag else self._released(run_id)

        if row.status == "deploying":
            return self._deployed(run_id)

        target = self.target(row.app_id)
        host = self.hosts(target.credentials, target.repo)

        if not isinstance(host, MergesPullRequests):
            return self._end(
                run_id,
                "blocked",
                f"the platform cannot read the CI of pull requests on {target.credentials.kind}: merge #{row.pr_number} on the code host",
            )

        pr = host.pull_request(target.repo, row.pr_number or 0)

        if pr.state == "merged":
            self._runs(
                lambda r: r.update(run_id, "merged", f"#{pr.number} on the code host")
            )

            return self._after_merge(run_id, target)

        if pr.state == "closed":
            return self._end(run_id, "blocked", f"#{pr.number} was closed")

        waited = now() - (row.waiting_since or now())
        required = self.configs.config_of(target.registry_id).ci_required

        if pr.checks == "failure":
            return self._end(
                run_id,
                "blocked",
                f"CI failed on {pr.sha[:12]}: #{pr.number} stays open",
                step="ci_failed",
            )

        if pr.checks == "pending" or (pr.checks is None and required):
            if pr.checks is None and waited >= NO_CHECK_WAIT:
                return self._end(
                    run_id,
                    "blocked",
                    f"no CI check reported on {pr.sha[:12]} within {int(NO_CHECK_WAIT.total_seconds() // 60)} minutes: #{pr.number} stays open",
                    step="ci_failed",
                )

            if waited >= CI_WAIT:
                return self._end(
                    run_id,
                    "blocked",
                    f"CI did not finish on {pr.sha[:12]} within {int(CI_WAIT.total_seconds() // 3600)} hours: #{pr.number} stays open",
                    step="ci_failed",
                )

            self._runs(lambda r: r.wait(run_id, "waiting_ci", now() + CHECK_EVERY))

            return {"status": "waiting_ci", "run_id": run_id}

        self._runs(
            lambda r: r.update(run_id, "ci_passed", pr.sha[:12], head_sha=pr.sha)
        )

        return self._merge(run_id, target)

    def _merge(self, run_id: str, target: Target) -> dict[str, Any]:
        row = self._row(run_id)

        if row.base in gitflow.STABLE and ApprovalRequests(
            self.database, self.queue
        ).holds(target.organization_id, target.app.project_id, "merge"):
            return self._held_merge(run_id, target, row)

        try:
            merged = MergeService(self.registry, self.configs).merge(
                target.registry_id,
                MergeRequest(
                    number=row.pr_number or 0,
                    dry_run=False,
                    credentials=target.credentials,
                ),
            )
        except (ServiceError, ActionPlatformError) as e:
            return self._end(run_id, "blocked", str(e), step="merge_blocked")

        self._runs(
            lambda r: r.update(
                run_id,
                "merged",
                f"#{row.pr_number}",
                merge_sha=merged.get("merge_sha") or "",
            )
        )
        emit(f"merged #{row.pr_number}")
        self.refresh(target)

        return self._after_merge(run_id, target)

    def _held_merge(self, run_id: str, target: Target, row: Any) -> dict[str, Any]:
        """A merge into the stable branch the policy holds: its merge job opens the request, and the run stops before the release and the deploy, which follow the approved merge by hand."""
        job = self.queue.enqueue(
            Kind.MERGE,
            self._payload(
                target,
                row.user_id,
                "merge",
                {"number": row.pr_number or 0, "dry_run": False},
            ),
            organization_id=target.organization_id,
            app_id=target.app.id,
            priority=USER,
        )

        return self._end(
            run_id,
            "blocked",
            f"#{row.pr_number} into {row.base} waits for an approval (merge job {job.id} opens the request); the run stops here: release and deploy once it is merged",
            step="merge_held",
        )

    def _after_merge(self, run_id: str, target: Target) -> dict[str, Any]:
        row = self._row(run_id)

        if not row.release:
            return self._end(run_id, "done", f"#{row.pr_number} is merged")

        job = self.queue.enqueue(
            Kind.RELEASE,
            self._payload(
                target,
                row.user_id,
                "release",
                {
                    "level": "patch",
                    "dry_run": False,
                    "branch": row.base,
                    "latest": True,
                },
            ),
            organization_id=target.organization_id,
            app_id=target.app.id,
            priority=USER,
        )
        self._runs(lambda r: r.update(run_id, release_job_id=job.id))
        self._runs(
            lambda r: r.wait(
                run_id,
                "releasing",
                now() + FOLLOW_EVERY,
                "release",
                f"patch from {row.base}",
            )
        )

        return {"status": "releasing", "run_id": run_id, "job": job.id}

    def _released(self, run_id: str) -> dict[str, Any]:
        row = self._row(run_id)
        job = self._job(row.release_job_id)

        if job is None or job.status == "failed":
            return self._end(
                run_id,
                "failed",
                f"the release failed: {job.error if job else 'its job is gone'}",
                step="release_failed",
            )

        if job.status != "done":
            return self._again(run_id, row, "releasing")

        result = json.loads(job.result or "{}")

        if result.get("approval"):
            return self._end(
                run_id,
                "blocked",
                f"the release waits for an approval: {result['approval']}; the run stops here: deploy once it is released",
                step="release_held",
            )

        version = str(result.get("next") or "")

        if not version:
            return self._end(
                run_id,
                "failed",
                "the release answered no version",
                step="release_failed",
            )

        tag = join_tag("", version)
        self._runs(lambda r: r.update(run_id, "released", tag, release_tag=tag))

        if not row.scope:
            return self._end(run_id, "done", f"released {tag}")

        return self._ready(run_id)

    def _ready(self, run_id: str) -> dict[str, Any]:
        row = self._row(run_id)

        with self.database.session() as db:
            release = ReleaseStore(db).get(row.app_id, row.release_tag or "")
            found = (
                ReadinessStore(db).get(release.id, row.scope or "")
                if release is not None
                else None
            )
            state = verdict(found) if found is not None else "pending"
            checks = ReadinessStore.checks_of(found) if found is not None else []

        if state == "blocked":
            failing = [
                str(c.get("detail") or c.get("name") or "")
                for c in checks
                if not c.get("ok", True)
            ]

            return self._end(
                run_id,
                "blocked",
                f"{row.release_tag} is not ready for {row.scope}: "
                + ("; ".join(f for f in failing if f) or "readiness failed"),
                step="readiness_blocked",
            )

        if state != "ok":
            if now() - (row.waiting_since or now()) >= JOB_WAIT:
                return self._end(
                    run_id,
                    "blocked",
                    f"the readiness of {row.release_tag} for {row.scope} did not finish within {int(JOB_WAIT.total_seconds() // 3600)} hours",
                    step="readiness_blocked",
                )

            self._runs(lambda r: r.wait(run_id, "releasing", now() + FOLLOW_EVERY))

            return {"status": "releasing", "run_id": run_id, "why": "readiness runs"}

        target = self.target(row.app_id)
        job = self.queue.enqueue(
            Kind.DEPLOY,
            self._payload(
                target,
                row.user_id,
                "deploy",
                {"stage": row.scope, "dry_run": False, "version": row.release_tag},
            ),
            organization_id=target.organization_id,
            app_id=target.app.id,
            priority=USER,
        )
        self._runs(lambda r: r.update(run_id, deploy_job_id=job.id))
        self._runs(
            lambda r: r.wait(
                run_id,
                "deploying",
                now() + FOLLOW_EVERY,
                "deploy",
                f"{row.release_tag} to {row.scope}",
            )
        )

        return {"status": "deploying", "run_id": run_id, "job": job.id}

    def _deployed(self, run_id: str) -> dict[str, Any]:
        row = self._row(run_id)
        job = self._job(row.deploy_job_id)

        if job is None or job.status == "failed":
            return self._end(
                run_id,
                "failed",
                f"the deploy failed: {job.error if job else 'its job is gone'}",
                step="deploy_failed",
            )

        if job.status != "done":
            return self._again(run_id, row, "deploying")

        return self._end(
            run_id,
            "done",
            f"{row.release_tag} deployed to {row.scope}",
            step="deployed",
        )

    def _again(self, run_id: str, row: Any, status: str) -> dict[str, Any]:
        if now() - (row.waiting_since or now()) >= JOB_WAIT:
            return self._end(
                run_id,
                "failed",
                f"the {'release' if status == 'releasing' else 'deploy'} did not finish within {int(JOB_WAIT.total_seconds() // 3600)} hours",
            )

        self._runs(lambda r: r.wait(run_id, status, now() + FOLLOW_EVERY))

        return {"status": status, "run_id": run_id}

    @staticmethod
    def _open(
        host: Any, repo: str, base: str, branch: str, head: str, title: str, body: str
    ) -> Any:
        with HostView(host, repo, branch, at=head) as view:
            return host.open_pr(
                Context(
                    repo_root=Deferred(view.materialize), branch=branch, files=view
                ),
                base=base,
                head=branch,
                title=title,
                body=body,
            )

    def _payload(
        self, target: Target, user_id: str | None, kind: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        return {
            "path": f"apps/{target.registry_id}/{kind}",
            "method": "POST",
            "body": body,
            "registry_id": target.registry_id,
            "organization_id": target.organization_id,
            "app_id": target.app.id,
            "user_id": user_id,
        }

    def refresh(self, target: Target) -> None:
        self.queue.enqueue(
            Kind.IMPORT,
            self._payload(target, None, "import", {}),
            organization_id=target.organization_id,
            app_id=target.app.id,
            dedupe_key=Kind.IMPORT,
            priority=SCHEDULED,
        )

    def _job(self, job_id: str | None) -> Job | None:
        if not job_id:
            return None

        with self.database.session() as db:
            job = db.get(Job, job_id)

            if job is not None:
                db.expunge(job)

            return job

    def target(self, app_id: str) -> Target:
        with self.database.session() as db:
            app = db.get(App, app_id)

            if app is None:
                raise ActionPlatformError(f"no app {app_id}")

            project = row_of(db, Project, app.project_id)
            organization = row_of(db, Organization, project.organization_id)
            directory = IntegrationsDirectory(db, self.sealer)
            credentials = HostCredentials(directory).for_app(
                organization.id, app, with_author=True, as_app=True
            )
            db.expunge(app)

        data = self.configs.get(app.registry_id) or {}

        try:
            entry = self.registry.get(app.registry_id)
            url, branch = entry.url, entry.default_branch
        except ActionPlatformError:
            url, branch = "", ""

        repo = str((data.get("source_host") or {}).get("repo") or "") or (
            GitUrl(url).repo if url else ""
        )

        if credentials is None or not credentials.token or not repo or not url:
            raise ActionPlatformError(
                "the app has no connected code host the platform can commit to"
            )

        return Target(
            app, organization.id, app.registry_id, repo, url, branch or "", credentials
        )

    def _row(self, run_id: str) -> Any:
        with self.database.session() as db:
            row = ChangeRuns(db).get(run_id)

            if row is not None:
                db.expunge(row)

            return row

    def _runs(self, change: Callable[[ChangeRuns], Any]) -> Any:
        with self.database.session() as db:
            done = change(ChangeRuns(db))
            db.commit()

            return done

    def _end(
        self, run_id: str, status: str, reason: str, step: str = ""
    ) -> dict[str, Any]:
        self._runs(lambda r: r.end(run_id, status, reason, step))
        emit(reason)

        return {"status": status, "run_id": run_id, "reason": reason}


def queue_check(queue: Any, row: Any, priority: int = SCHEDULED) -> str:
    job = queue.enqueue(
        Kind.CHANGE_RUN,
        {
            "phase": CHECK,
            "run_id": row.id,
            "organization_id": row.organization_id,
            "app_id": row.app_id,
        },
        organization_id=row.organization_id,
        app_id=row.app_id,
        dedupe_key=f"{CHECK}:{row.id}",
        priority=priority,
    )

    return job.id


__all__ = [
    "AUTOMATIC",
    "CHECK",
    "CHECK_EVERY",
    "CI_WAIT",
    "MANUAL",
    "NO_CHECK_WAIT",
    "START",
    "ChangeFlow",
    "able",
    "base_of",
    "build_host",
    "message_of",
    "queue_check",
    "slug_of",
]
