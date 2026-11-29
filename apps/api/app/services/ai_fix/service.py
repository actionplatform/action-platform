"""Fix with AI for one app: the organization's model works on a temporary checkout in a sandbox, the platform runs the app's tests itself, and only when they pass commits on a git-flow branch and opens the pull request through its own push path."""

from __future__ import annotations

import base64
import logging
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from action_platform.abc.ai import AIProvider
from action_platform.abc.sandbox import CommandResult, Sandbox
from action_platform.core.ai.agent import AgentOutcome, AIAgent, Budget, fix_prompt
from action_platform.core.ai.masking import SecretMasker
from action_platform.core.ai.tools import app_commands, fix_toolset
from action_platform.core.ai.tools.commands import tail
from action_platform.core.ai.tools.files import SKIPPED
from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow import gitflow
from action_platform.core.flow.local.repository import Repository
from action_platform.core.wiring import wired
from action_platform.runtime.logging import emit
from app.core.db.database import Database
from app.core.db.models import App, Organization, Project
from app.core.shared.clock import now
from app.repositories.ai import AiStore
from app.repositories.ai_fix import AiFixRuns
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.organization import OrganizationsReads
from app.repositories.workspace.registry import Registry
from app.schemas import PushBranchRequest, SourceCredentials
from app.services.activity import PushService
from app.services.ai.factory import ProviderFactory
from app.services.ai_fix.ci_mode import CiMode, HostFactory, build_host
from app.services.ai_fix.resume import ATTEMPT, CHECK, CiResume
from app.services.ai_fix.sandbox import SandboxConfig, open_sandbox
from app.services.ai_fix.titles import CI, KINDS, SECURITY, title_of
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.jobs.queue import JobQueue
from app.services.security.scan import where
from app.services.workspace import git_auth as auth
from app.services.workspace.host import host_refs

log = logging.getLogger(__name__)

TEST_TAIL = 60
MASKER = SecretMasker()
NO_HOOKS = ("-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false")
Opener = Callable[[Path, Path, SandboxConfig], Sandbox]


@dataclass(frozen=True)
class Target:
    app: App
    organization_id: str
    repo: str
    url: str
    branch: str
    credentials: SourceCredentials


def branch_of(kind: str, at: datetime, run: int | None = None) -> str:
    slug = f"ci-run-{run}" if kind == CI and run else "security"

    return f"bugfix/{at:%Y%m%d}-ai-{slug}"


def restore_git(root: Path, pristine: Path) -> None:
    """Put back the `.git` the platform cloned: whatever a command in the sandbox wrote there (hooks, config) never runs on the worker."""
    shutil.rmtree(root / ".git", ignore_errors=True)
    shutil.copytree(pristine, root / ".git", symlinks=True)


def changed_files(root: Path) -> list[str]:
    """Files the session added or changed, minus dependency and build folders and files that hold secrets by name."""
    repo = Repository(root)
    out = repo.run(
        [*NO_HOOKS, "ls-files", "-z", "--modified", "--others", "--exclude-standard"]
    )
    paths: list[str] = []

    for path in dict.fromkeys(out.split("\0")):
        if not path:
            continue

        parts = path.split("/")

        if any(p in SKIPPED for p in parts) or MASKER.secret_file(parts[-1]):
            continue

        if (root / path).is_symlink():
            continue

        paths.append(path)

    return paths


def diff_stats(root: Path, paths: list[str]) -> str:
    return Repository(root).run(["diff", "--cached", "--stat", "--", *paths]).strip()


def body_of(
    kind: str,
    outcome: AgentOutcome,
    stats: str,
    test: CommandResult,
    transcript: str,
    isolation: str,
) -> str:
    what = (
        "the vulnerabilities the platform's dependency bump cannot fix"
        if kind == SECURITY
        else "the failed CI run"
    )
    lines = [
        f"The organization's AI agent ({outcome.provider}/{outcome.model}) worked on {what} in a sandbox ({isolation}); the platform ran the app's tests on the result before opening this pull request. Review it like any other change: it goes through CI and review, and the platform never merges or deploys it.",
        "",
        "## Summary",
        "",
        outcome.summary or "(no summary)",
        "",
        "## Changes",
        "",
        "```",
        stats,
        "```",
        "",
        "## Tests in the sandbox",
        "",
        "```",
        MASKER.redact(tail(test, TEST_TAIL)),
        "```",
        "",
        f"{outcome.steps} turns, {outcome.usage.total} tokens, {outcome.seconds:.0f}s. Transcript: {transcript}",
    ]

    return "\n".join(lines) + "\n"


class AiFix:
    def __init__(
        self,
        database: Database,
        sealer: Any,
        registry: Registry,
        configs: ConfigStore | None = None,
        sandbox: SandboxConfig | None = None,
        open: Opener = open_sandbox,
        provider: AIProvider | None = None,
        budget: Budget | None = None,
        public_url: str = "",
        hosts: HostFactory = build_host,
        queue: Any = None,
    ) -> None:
        self.database = database
        self.sealer = sealer
        self.registry = registry
        self.configs = configs or ConfigStore(database)
        self.sandbox = sandbox or SandboxConfig.from_env()
        self.open = open
        self.provider = provider
        self.budget = budget or Budget()
        self.public_url = public_url.rstrip("/")
        self.hosts = hosts
        self.queue = queue

    def run(self, job_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """The run of job `job_id`, or a check or an attempt of the CI-mode run it names; any error ends it as failed, never retried, so a model is never paid twice for one click."""
        if payload.get("phase") in (CHECK, ATTEMPT):
            return self._resume(job_id, payload)

        if self._cancelled(job_id):
            self._runs(lambda r: r.queued(job_id, payload))
            self._runs(
                lambda r: r.ended(job_id, "cancelled", "cancelled before it started")
            )

            return {"status": "cancelled", "reason": "cancelled before it started"}

        joined = self._joined(job_id, payload)

        if joined is not None:
            return joined

        try:
            if payload.get("mode") == "ci":
                return CiMode(self, self.hosts).start(job_id, payload)

            return self._run(job_id, payload)
        except Exception as e:
            reason = str(e) or type(e).__name__
            self._runs(lambda r: r.queued(job_id, payload))
            self._runs(lambda r: r.ended(job_id, "failed", reason))

            if isinstance(e, ActionPlatformError):
                raise

            raise ActionPlatformError(reason) from e

    def _resume(self, job_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        run_id = payload["run_id"]
        resume = CiResume(
            self, CiMode(self, self.hosts), self.queue or JobQueue(self.database)
        )

        try:
            if payload["phase"] == CHECK:
                return resume.check(payload)

            return resume.attempt(job_id, payload)
        except Exception as e:
            reason = str(e) or type(e).__name__
            self._runs(lambda r: r.ended(run_id, "failed", reason))

            if isinstance(e, ActionPlatformError):
                raise

            raise ActionPlatformError(reason) from e

    def _run(self, job_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        kind = payload["kind"]
        provider = self._provider(payload["organization_id"])
        target = self._target(payload["app_id"])
        run = payload.get("run")
        refs = host_refs(target.url, target.credentials)
        base = self.base_of(target, refs, payload.get("ref") or "")
        head = branch_of(kind, now(), run)
        self._runs(lambda r: r.start(job_id, payload, base, head, self.sandbox.kind))

        with tempfile.TemporaryDirectory(prefix="ap-ai-fix-") as tmp:
            folder = Path(tmp)
            root = folder / "repo"

            with auth.git_auth(target.credentials):
                emit(f"cloning {target.repo} at {base}")
                clone = Repository.clone(target.url, root, branch=base, blobless=True)

            pristine = folder / "git"
            shutil.copytree(root / ".git", pristine, symlinks=True)

            with self.open(root, folder / "sandbox", self.sandbox) as sandbox:
                emit(f"sandbox: {sandbox.isolation}")
                agent = AIAgent(
                    provider,
                    fix_toolset(sandbox),
                    self.budget,
                    should_stop=lambda: self._cancelled(job_id),
                    on_event=emit,
                )
                outcome = agent.run(fix_prompt(), payload["brief"])
                outcome.summary = MASKER.redact(outcome.summary)
                self._usage(target.organization_id, outcome)
                self._runs(lambda r: r.transcript(job_id, outcome))

                if not outcome.finished:
                    return self._report(
                        job_id, outcome, f"no pull request: {outcome.reason}"
                    )

                if not app_commands(root).verbs:
                    return self._report(
                        job_id,
                        outcome,
                        "no pull request: the platform cannot run the app's tests (platform.toml names no language or [build] test)",
                    )

                emit("platform: running the app's tests")
                install = sandbox.run(["ap-build", "install"], network=True)
                test = sandbox.run(["ap-build", "test"]) if install.ok else install
                emit(f"platform: tests {'passed' if test.ok else 'failed'}")

                if not test.ok:
                    return self._report(
                        job_id,
                        outcome,
                        "no pull request: the app's tests fail on the agent's changes",
                        MASKER.redact(tail(test, TEST_TAIL)),
                    )

            restore_git(root, pristine)
            paths = changed_files(root)

            if not paths:
                return self._report(
                    job_id, outcome, "no pull request: the agent changed nothing"
                )

            title = title_of(kind, target.app, run)
            bundle = folder / "push.bundle"

            with auth.git_auth(target.credentials):
                clone.run(["checkout", "-q", "-b", head])
                clone.run(["add", "--", *paths])
                stats = diff_stats(root, paths)
                clone.run([*NO_HOOKS, "commit", "-m", title, "--end-of-options"])
                wired.gitflow(root).bundle(bundle)

            body = body_of(
                kind,
                outcome,
                stats,
                test,
                self._transcript_url(target.app, job_id),
                sandbox.isolation,
            )

            pushed = PushService(self.registry, self.configs).push(
                target.app.registry_id,
                PushBranchRequest(
                    branch=head,
                    bundle=base64.b64encode(bundle.read_bytes()).decode("ascii"),
                    pull_request=True,
                    title=title,
                    body=body,
                    credentials=target.credentials,
                ),
            )

        pr = pushed.get("pull_request") or {}
        self._runs(lambda r: r.opened(job_id, head, pr.get("number"), pr.get("url")))
        emit(f"opened {pr.get('url')}")

        return {
            "status": "pr_opened",
            "pull_request": {"number": pr.get("number"), "url": pr.get("url")},
            "branch": head,
            "base": base,
            "summary": outcome.summary,
            "agent": outcome.as_dict(),
            "files": paths,
        }

    @staticmethod
    def base_of(target: Target, refs: Any, wanted: str) -> str:
        """The branch the fix starts from and its pull request targets: `wanted` when git-flow lets a bugfix target it, else develop, else the default branch."""
        default = target.branch or refs.default_branch or "main"
        allowed = gitflow.current().allowed_targets(
            "bugfix/0", default, "develop" in refs.branches
        )

        if wanted in allowed:
            return wanted

        return "develop" if "develop" in allowed else default

    def _joined(self, job_id: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        """A job queued in a race with another start of the same target, whose run already holds it: it does nothing."""
        with self.database.session() as db:
            runs = AiFixRuns(db)

            if runs.get(job_id) is not None:
                return None

            target = payload.get("target") or payload.get("kind") or ""
            active = runs.active(payload["app_id"], target)

        if active is None:
            return None

        return {"status": "joined", "job_id": active.job_id}

    def _provider(self, organization_id: str) -> AIProvider:
        if self.provider is not None:
            return self.provider

        with self.database.session() as db:
            factory = ProviderFactory(AiStore(db, self.sealer))
            factory.check_budget(organization_id)
            provider = factory.for_organization(organization_id)

        if provider is None:
            raise ActionPlatformError(
                "the organization has not enabled AI: an admin turns it on under Settings › AI"
            )

        return provider

    def _target(self, app_id: str) -> Target:
        with self.database.session() as db:
            app = db.get(App, app_id)

            if app is None:
                raise ActionPlatformError(f"no app {app_id}")

            project = db.get(Project, app.project_id)
            organization = db.get(Organization, project.organization_id)
            directory = IntegrationsDirectory(db, self.sealer)
            creds = directory.credentials_for(
                organization.id, directory.app_host_id(organization.id, app)
            )
            name, email = OrganizationsReads(db).git_author_of(organization.id)
            db.expunge(app)

        repo, url, branch = where(app, self.registry, self.configs)

        if creds is None or not repo or not url:
            raise ActionPlatformError(
                "the app has no connected code host the platform can push to"
            )

        credentials = SourceCredentials(
            **{**creds.as_dict(), "author_name": name, "author_email": email}
        )

        return Target(app, organization.id, repo, url, branch, credentials)

    def _runs(self, change: Callable[[AiFixRuns], Any]) -> Any:
        with self.database.session() as db:
            done = change(AiFixRuns(db))
            db.commit()

            return done

    def _cancelled(self, job_id: str) -> bool:
        return bool(self._runs(lambda r: r.cancel_requested(job_id)))

    def _usage(self, organization_id: str, outcome: AgentOutcome) -> None:
        with self.database.session() as db:
            AiStore(db, self.sealer).add_usage(
                organization_id, outcome.usage.input_tokens, outcome.usage.output_tokens
            )
            db.commit()

    def _report(
        self, job_id: str, outcome: AgentOutcome, reason: str, tests: str = ""
    ) -> dict[str, Any]:
        status = "cancelled" if outcome.status == "cancelled" else "no_pr"
        self._runs(lambda r: r.ended(job_id, status, reason, tests))
        emit(reason)

        return {
            "status": status,
            "reason": reason,
            "summary": outcome.summary,
            "tests": tests,
            "agent": outcome.as_dict(),
            "tried": [
                {"tool": e.tool, "ok": e.ok}
                for e in outcome.transcript
                if e.role == "tool"
            ],
        }

    def _transcript_url(self, app: App, job_id: str) -> str:
        path = f"/projects/{app.project_id}/apps/{app.id}/ai-fix/{job_id}"

        return f"{self.public_url}{path}" if self.public_url else path


__all__ = [
    "CI",
    "KINDS",
    "SECURITY",
    "AiFix",
    "body_of",
    "branch_of",
    "changed_files",
    "title_of",
]
