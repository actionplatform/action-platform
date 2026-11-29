"""Fix with AI in CI mode: nothing runs on the platform. The agent reads the app's files through the code host and writes them in memory; the platform opens an issue, commits on a `bugfix/<issue>-<slug>` branch through the host's API, audits git-flow and opens a draft pull request that the app's own CI tests."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from action_platform.abc.source_host import (
    CreatesIssues,
    LabelsPullRequests,
    MergesPullRequests,
    ReadsRepository,
    ReadsTree,
    WritesRepository,
)
from action_platform.core.ai.agent import AgentOutcome, AIAgent, ci_fix_prompt
from action_platform.core.ai.masking import SecretMasker
from action_platform.core.ai.tools.staged import StagedFiles, staged_toolset
from action_platform.core.context import Context, Deferred
from action_platform.core.exception import ActionPlatformError, ConfigError
from action_platform.core.flow import gitflow
from action_platform.core.flow.hosted.remote_audit import audit
from action_platform.core.remote_view import HostView
from action_platform.providers.source import build_source_host
from action_platform.runtime.logging import emit
from app.core.db.models import App
from app.core.shared.clock import now
from app.schemas import SourceCredentials
from app.services.ai_fix.titles import CI, SECURITY, title_of
from app.services.ci.service import CiService
from app.services.workspace.host import host_refs

if TYPE_CHECKING:
    from app.services.ai_fix.service import AiFix, Target

log = logging.getLogger(__name__)

LABEL = "ai-fix"
LABEL_COLOR = "6f42c1"
LABEL_TEXT = "Opened by Fix with AI; reviewed like any other change"
CHECK_EVERY = timedelta(minutes=2)
NO_CI = "none"
SLUG = re.compile(r"[^a-z0-9]+")
MASKER = SecretMasker()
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
    """Whether CI mode can work on `host`: read its tree and files, open an issue, commit and open a draft pull request through its API."""
    return all(
        isinstance(host, p)
        for p in (ReadsRepository, ReadsTree, WritesRepository, CreatesIssues)
    )


def slug_of(kind: str, run: int | None) -> str:
    text = f"ai-ci-run-{run}" if kind == CI and run else "ai-security"

    return SLUG.sub("-", text.lower()).strip("-")[:40]


def issue_text(kind: str, app: App, run: int | None, brief: str) -> tuple[str, str]:
    what = (
        f"the failed CI run #{run} of {app.name}"
        if kind == CI
        else f"the vulnerabilities of {app.name} the dependency bump leaves"
    )
    title = f"Fix with AI: {what}"
    body = "\n".join(
        [
            f"Fix with AI works on {what}. Its draft pull request closes this issue.",
            "",
            "<details><summary>Brief</summary>",
            "",
            MASKER.redact(brief)[:20_000],
            "",
            "</details>",
            "",
        ]
    )

    return title, body


def body_of(
    kind: str,
    outcome: AgentOutcome,
    issue: int,
    files: dict[str, str],
    added: frozenset[str],
    tested: bool,
    transcript: str,
) -> str:
    what = (
        "the vulnerabilities the platform's dependency bump cannot fix"
        if kind == SECURITY
        else "the failed CI run"
    )
    tests = (
        "The app's CI tests this pull request. The platform marks it ready for review once CI is green; when CI fails, the agent tries again on this branch, 3 attempts in all, and the pull request stays a draft if CI still fails."
        if tested
        else "Not tested: the app has no CI the platform reads, and nothing ran on the platform. It stays a draft; test it before marking it ready."
    )
    lines = [
        f"The organization's AI agent ({outcome.provider}/{outcome.model}) worked on {what} in CI mode: it read and wrote files through the code host's API and ran nothing. Review it like any other change: the platform never merges or deploys it.",
        "",
        f"Closes #{issue}",
        "",
        "## Summary",
        "",
        MASKER.redact(outcome.summary) or "(no summary)",
        "",
        "## Changes",
        "",
        *(f"- `{p}`{' (new)' if p in added else ''}" for p in sorted(files)),
        "",
        "## Tests",
        "",
        tests,
        "",
        f"{outcome.steps} turns, {outcome.usage.total} tokens, {outcome.seconds:.0f}s. Transcript: {transcript}",
    ]

    return "\n".join(lines) + "\n"


def draft(
    host: Any, repo: str, base: str, branch: str, head: str, title: str, body: str
) -> Any:
    """Open the draft pull request of `branch` at `head` into `base`."""
    with HostView(host, repo, branch, at=head) as view:
        return host.open_pr(
            Context(repo_root=Deferred(view.materialize), branch=branch, files=view),
            base=base,
            head=branch,
            title=title,
            body=body,
            draft=True,
        )


class CiMode:
    """One CI-mode run of `fix`, the AiFix job that owns the provider, the target and the run row."""

    def __init__(self, fix: AiFix, hosts: HostFactory = build_host) -> None:
        self.fix = fix
        self.hosts = hosts

    def host_of(self, target: Target) -> Any:
        host = self.hosts(target.credentials, target.repo)

        if not able(host):
            raise ActionPlatformError(
                f"Fix with AI in CI mode commits and opens pull requests through the code host's API, which the platform does not do on {target.credentials.kind}: use sandbox mode"
            )

        return host

    def ci_kind(self, target: Target) -> str:
        with self.fix.database.session() as db:
            return CiService(db, self.fix.sealer).kind_of(
                target.organization_id, target.app
            )

    def start(self, job_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        if payload.get("pull_request") is not None:
            return self.start_on_pull_request(job_id, payload)

        kind = payload["kind"]
        run = payload.get("run")
        provider = self.fix._provider(payload["organization_id"])
        target = self.fix._target(payload["app_id"])
        host = self.host_of(target)
        refs = host_refs(target.url, target.credentials)
        base = self.fix.base_of(target, refs, payload.get("ref") or "")
        base_sha = refs.branches.get(base) or ""

        if not base_sha:
            raise ActionPlatformError(f"{target.app.name} has no branch {base}")

        self.fix._runs(lambda r: r.start(job_id, payload, base, "", ""))
        emit(f"reading {target.repo} at {base} through the code host")

        with HostView(host, target.repo, base, at=base_sha) as view:
            files = StagedFiles(view, lambda: host.tree(target.repo, base_sha))
            outcome = self._agent(
                job_id, target.organization_id, provider, files, payload["brief"]
            )

            if not outcome.finished:
                return self.fix._report(
                    job_id, outcome, f"no pull request: {outcome.reason}"
                )

            changes = files.changed()
            added = files.added() & frozenset(changes)

        if not changes:
            return self.fix._report(
                job_id, outcome, "no pull request: the agent changed nothing"
            )

        tested = self.ci_kind(target) != NO_CI
        title, text = issue_text(kind, target.app, run, payload["brief"])
        issue = host.create_issue(target.repo, title, text)
        branch = f"bugfix/{issue.number}-{slug_of(kind, run)}"
        message = f"{title_of(kind, target.app, run)} (#{issue.number})"
        self.fix._runs(lambda r: r.issued(job_id, issue.number, issue.url, branch))
        emit(f"opened issue #{issue.number}")
        problems = [
            p
            for p in (gitflow.check_branch(branch), gitflow.check_commit(message))
            if p
        ]

        if problems:
            return self._failed(job_id, "git-flow refuses: " + "; ".join(problems))

        head = host.commit_files(
            branch, base_sha, message, changes, added=added, create=True
        )
        emit(f"committed {len(changes)} file(s) on {branch}")
        report = audit(host, target.repo, branch, refs, [])

        if report.problems:
            return self._failed(
                job_id, "the git-flow audit fails: " + "; ".join(report.problems)
            )

        body = body_of(
            kind,
            outcome,
            issue.number,
            changes,
            added,
            tested,
            self.fix._transcript_url(target.app, job_id),
        )
        pr = draft(host, target.repo, base, branch, head, message, body)
        emit(f"opened draft {pr.url}")
        self._label(host, target.repo, pr.number)
        self.fix._runs(lambda r: r.drafted(job_id, base_sha, head, pr.number, pr.url))

        if tested:
            self.fix._runs(lambda r: r.waiting(job_id, head, now() + CHECK_EVERY))
            status = "waiting_ci"
        else:
            self.fix._runs(
                lambda r: r.ended(
                    job_id,
                    "unverified",
                    "the app has no CI: the draft pull request was not tested",
                )
            )
            status = "unverified"

        return {
            "status": status,
            "mode": "ci",
            "issue": {"number": issue.number, "url": issue.url},
            "pull_request": {"number": pr.number, "url": pr.url, "draft": True},
            "branch": branch,
            "base": base,
            "head_sha": head,
            "summary": outcome.summary,
            "agent": outcome.as_dict(),
            "files": sorted(changes),
        }

    def start_on_pull_request(
        self, job_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        """The run on an open fix pull request: the agent reads and commits on its branch; no issue, branch or pull request is opened, and the pull request's CI tests the commit."""
        kind = payload["kind"]
        number = payload["pull_request"]
        provider = self.fix._provider(payload["organization_id"])
        target = self.fix._target(payload["app_id"])
        host = self.host_of(target)

        if not isinstance(host, MergesPullRequests):
            raise ActionPlatformError(
                f"the platform cannot read pull requests on {target.credentials.kind}: Fix with AI on an existing pull request is not available there"
            )

        pr = host.pull_request(target.repo, number)

        if pr.state != "open":
            raise ActionPlatformError(f"#{number} is {pr.state}, not open")

        refs = host_refs(target.url, target.credentials)
        branch = pr.head
        head = refs.branches.get(branch) or ""
        base_sha = refs.branches.get(pr.base) or ""

        if not head:
            raise ActionPlatformError(
                f"the branch {branch} of #{number} is not on {target.repo}: a pull request from a fork cannot take Fix with AI"
            )

        if not base_sha:
            raise ActionPlatformError(f"{target.app.name} has no branch {pr.base}")

        problems = [
            p
            for p in (
                gitflow.check_branch(branch),
                gitflow.check_protected(branch),
            )
            if p
        ]

        if problems:
            return self._failed(job_id, "git-flow refuses: " + "; ".join(problems))

        self.fix._runs(lambda r: r.start(job_id, payload, pr.base, branch, ""))
        emit(f"reading {target.repo} at {branch} (#{number}) through the code host")

        with HostView(host, target.repo, branch, at=head) as view:
            files = StagedFiles(view, lambda: host.tree(target.repo, head))
            outcome = self._agent(
                job_id, target.organization_id, provider, files, payload["brief"]
            )

            if not outcome.finished:
                return self.fix._report(
                    job_id, outcome, f"nothing committed: {outcome.reason}"
                )

            changes = files.changed()
            added = files.added() & frozenset(changes)

        if not changes:
            return self.fix._report(
                job_id, outcome, "nothing committed: the agent changed nothing"
            )

        message = f"{title_of(kind, target.app)} (#{number})"
        problem = gitflow.check_commit(message)

        if problem:
            return self._failed(job_id, f"git-flow refuses: {problem}")

        sha = host.commit_files(branch, head, message, changes, added=added)
        emit(f"committed {len(changes)} file(s) on {branch}")
        report = audit(host, target.repo, branch, refs, [])

        if report.problems:
            return self._failed(
                job_id, "the git-flow audit fails: " + "; ".join(report.problems)
            )

        self._label(host, target.repo, number)
        self.fix._runs(lambda r: r.onto(job_id, base_sha, sha, number, pr.url))

        if self.ci_kind(target) != NO_CI:
            self.fix._runs(lambda r: r.waiting(job_id, sha, now() + CHECK_EVERY))
            status = "waiting_ci"
        else:
            self.fix._runs(
                lambda r: r.ended(
                    job_id,
                    "unverified",
                    f"the app has no CI: the commit on #{number} was not tested",
                )
            )
            status = "unverified"

        return {
            "status": status,
            "mode": "ci",
            "pull_request": {"number": number, "url": pr.url, "draft": pr.draft},
            "branch": branch,
            "base": pr.base,
            "head_sha": sha,
            "summary": outcome.summary,
            "agent": outcome.as_dict(),
            "files": sorted(changes),
        }

    def _agent(
        self,
        job_id: str,
        organization_id: str,
        provider: Any,
        files: StagedFiles,
        brief: str,
    ) -> AgentOutcome:
        agent = AIAgent(
            provider,
            staged_toolset(files),
            self.fix.budget,
            should_stop=lambda: self.fix._cancelled(job_id),
            on_event=emit,
        )
        outcome = agent.run(ci_fix_prompt(), brief)
        outcome.summary = MASKER.redact(outcome.summary)
        self.fix._usage(organization_id, outcome)
        self.fix._runs(lambda r: r.transcript(job_id, outcome))

        return outcome

    def _label(self, host: Any, repo: str, number: int) -> None:
        if not isinstance(host, LabelsPullRequests):
            return

        try:
            done = host.label_pull_request(repo, number, LABEL, LABEL_COLOR, LABEL_TEXT)
        except ActionPlatformError:
            done = False

        if not done:
            emit(f"could not label #{number} {LABEL}: the token may not")

    def _failed(self, job_id: str, reason: str) -> dict[str, Any]:
        self.fix._runs(lambda r: r.ended(job_id, "failed", reason))
        emit(reason)

        return {"status": "failed", "reason": reason}


__all__ = [
    "CHECK_EVERY",
    "LABEL",
    "CiMode",
    "able",
    "body_of",
    "build_host",
    "draft",
    "issue_text",
    "slug_of",
]
