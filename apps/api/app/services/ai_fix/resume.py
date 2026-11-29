"""A CI-mode run after its draft pull request is open: a check reads the pull request's CI through the code host, marks it ready for review when green, and on red queues another attempt of the agent on the same branch, up to `MAX_ATTEMPTS`. It never merges."""

from __future__ import annotations

import difflib
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from action_platform.abc.source_host import (
    DescribesChanges,
    ListsChangedFiles,
    MergesPullRequests,
    ReadiesPullRequests,
    UpdatesPullRequests,
)
from action_platform.core.ai.tools.staged import StagedFiles
from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow import gitflow
from action_platform.core.remote_view import HostView
from action_platform.runtime.logging import emit
from app.core.db.models import AiFixRun
from app.core.shared.clock import now
from app.repositories.ai_fix import WAITING
from app.services.ai_fix.ci_mode import CHECK_EVERY, MASKER, CiMode
from app.services.ai_fix.runs import MAX_ATTEMPTS, SECURITY_TARGET
from app.services.ci.prompt import clean, tail_of
from app.services.ci.service import CiService
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import SCHEDULED, USER

if TYPE_CHECKING:
    from app.services.ai_fix.service import AiFix, Target

CHECK, ATTEMPT = "check", "attempt"
NO_CHECK_WAIT = timedelta(minutes=15)
CI_WAIT = timedelta(hours=6)
LOG_BYTES = 24 * 1024
MAX_DIFF_FILES = 20
DIFF_CHARS = 30_000
MAX_FAILED = 5


def existing(row: AiFixRun) -> bool:
    """Whether the run works on a pull request that was already open, not one it opened."""
    return (row.target or "").startswith(f"{SECURITY_TARGET}:pr:")


def left(row: AiFixRun) -> str:
    return "is left as it is" if existing(row) else "stays a draft"


def check_payload(row: AiFixRun) -> dict[str, Any]:
    return {
        "phase": CHECK,
        "run_id": row.job_id,
        "organization_id": row.organization_id,
        "app_id": row.app_id,
        "kind": row.kind,
        "mode": "ci",
    }


def queue_check(queue: Any, row: AiFixRun, priority: int = SCHEDULED) -> str:
    """One queued check per run."""
    job = queue.enqueue(
        Kind.AI_FIX,
        check_payload(row),
        organization_id=row.organization_id,
        app_id=row.app_id,
        dedupe_key=f"{CHECK}:{row.job_id}",
        priority=priority,
    )

    return job.id


def verdict(checks: str | None, waited: timedelta) -> str:
    """What the pull request's CI says: green, red, still running, or nothing reported for too long."""
    if checks == "success":
        return "green"

    if checks == "failure":
        return "red"

    if checks is None and waited >= NO_CHECK_WAIT:
        return "unverified"

    if waited >= CI_WAIT:
        return "timeout"

    return "pending"


def diff_of(host: Any, repo: str, base: str, head: str) -> str:
    """The change so far, `base` to `head`, as a unified diff of the files the host lists."""
    if not isinstance(host, ListsChangedFiles):
        return "(the code host does not list the changed files)"

    paths = [
        p
        for p in host.changed_files(repo, base, head) or []
        if not MASKER.secret_file(p)
    ]
    parts: list[str] = []

    for path in paths[:MAX_DIFF_FILES]:
        before = (host.file(repo, base, path) or "").splitlines(keepends=True)
        after = (host.file(repo, head, path) or "").splitlines(keepends=True)
        parts.append(
            "".join(difflib.unified_diff(before, after, f"a/{path}", f"b/{path}"))
        )

    text = MASKER.redact("".join(parts))

    if len(paths) > MAX_DIFF_FILES:
        text += f"\n[{len(paths) - MAX_DIFF_FILES} more file(s)]"

    return text[:DIFF_CHARS] or "(no change)"


class CiResume:
    """The check and the attempts of a CI-mode run, `run_id` the job that started it."""

    def __init__(self, fix: AiFix, mode: CiMode, queue: Any) -> None:
        self.fix = fix
        self.mode = mode
        self.queue = queue

    def row(self, run_id: str) -> AiFixRun | None:
        with self.fix.database.session() as db:
            row = db.get(AiFixRun, run_id)

            if row is not None:
                db.expunge(row)

            return row

    def check(self, payload: dict[str, Any]) -> dict[str, Any]:
        run_id = payload["run_id"]
        row = self.row(run_id)

        if row is None or row.status != WAITING:
            return {"status": "skipped", "run_id": run_id}

        target = self.fix._target(row.app_id)
        host = self.mode.host_of(target)

        if not isinstance(host, MergesPullRequests):
            raise ActionPlatformError(
                f"the platform cannot read the CI of pull requests on {target.credentials.kind}"
            )

        try:
            pr = host.pull_request(target.repo, row.pr_number or 0)
        except ActionPlatformError as e:
            return self._again(row, row.head_sha, f"cannot read #{row.pr_number}: {e}")

        if pr.state == "merged":
            return self._end(row, "ready", f"#{pr.number} was merged")

        if pr.state == "closed":
            return self._end(row, "failed", f"#{pr.number} was closed")

        found = verdict(pr.checks, now() - (row.waiting_since or now()))

        if found == "pending":
            return self._again(row, pr.sha, "CI runs")

        if found == "unverified":
            if not existing(row):
                self._untested(host, target, pr.number, pr.sha)

            return self._end(
                row,
                "unverified",
                f"no CI check reported on {pr.sha[:12]} within {int(NO_CHECK_WAIT.total_seconds() // 60)} minutes: the {'commit on the pull request' if existing(row) else 'draft pull request'} was not tested",
            )

        if found == "timeout":
            return self._end(
                row,
                "failed",
                f"CI did not finish on {pr.sha[:12]} within {int(CI_WAIT.total_seconds() // 3600)} hours; #{pr.number} {left(row)}",
            )

        if found == "green":
            if pr.draft and isinstance(host, ReadiesPullRequests):
                host.mark_ready(target.repo, pr.number)

            return self._end(
                row,
                "ready",
                f"CI is green on {pr.sha[:12]}: #{pr.number} is ready for review",
            )

        if row.attempt >= MAX_ATTEMPTS:
            return self._end(
                row,
                "failed",
                f"CI still fails after {MAX_ATTEMPTS} attempts; #{pr.number} {left(row)}",
            )

        attempt = row.attempt + 1
        self.fix._runs(
            lambda r: r.attempting(run_id, attempt, f"CI fails on {pr.sha[:12]}")
        )
        job = self.queue.enqueue(
            Kind.AI_FIX,
            {**check_payload(row), "phase": ATTEMPT, "head_sha": pr.sha},
            organization_id=row.organization_id,
            app_id=row.app_id,
            dedupe_key=f"{ATTEMPT}:{run_id}",
            priority=USER,
        )
        emit(f"CI fails on #{pr.number}: attempt {attempt} queued")

        return {
            "status": "attempt",
            "run_id": run_id,
            "attempt": attempt,
            "job": job.id,
        }

    def attempt(self, job_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        run_id = payload["run_id"]
        row = self.row(run_id)

        if row is None or row.status != "running":
            return {"status": "skipped", "run_id": run_id}

        if row.cancel_requested:
            return self._end(row, "cancelled", "cancelled before the attempt")

        head = payload.get("head_sha") or row.head_sha
        provider = self.fix._provider(row.organization_id)
        target = self.fix._target(row.app_id)
        host = self.mode.host_of(target)
        brief = self.brief(row, target, host, head)

        with HostView(host, target.repo, row.branch, at=head) as view:
            files = StagedFiles(view, lambda: host.tree(target.repo, head))
            outcome = self.mode._agent(
                run_id, row.organization_id, provider, files, brief
            )

            if outcome.status == "cancelled":
                return self._end(row, "cancelled", "cancelled during the attempt")

            if not outcome.finished:
                return self._end(
                    row, "failed", f"attempt {row.attempt}: {outcome.reason}"
                )

            changes = files.changed()
            added = files.added() & frozenset(changes)

        if not changes:
            return self._end(
                row,
                "failed",
                f"attempt {row.attempt} changed nothing; #{row.pr_number} {left(row)}",
            )

        message = f"fix: make CI pass, attempt {row.attempt} of Fix with AI (#{row.issue_number or row.pr_number})"
        problem = gitflow.check_commit(message)

        if problem:
            return self._end(row, "failed", f"git-flow refuses: {problem}")

        sha = host.commit_files(row.branch, head, message, changes, added=added)
        emit(f"attempt {row.attempt}: committed {len(changes)} file(s) on {row.branch}")
        self.fix._runs(lambda r: r.waiting(run_id, sha, now() + CHECK_EVERY))

        return {
            "status": WAITING,
            "run_id": run_id,
            "attempt": row.attempt,
            "head_sha": sha,
            "files": sorted(changes),
        }

    def brief(self, row: AiFixRun, target: Target, host: Any, head: str) -> str:
        """The original brief, the failed checks with their log tails, and the change so far."""
        failed, logs = self._failures(target, head)
        lines = [
            f"# Attempt {row.attempt} of {MAX_ATTEMPTS}: CI fails on {'pull request' if existing(row) else 'draft pull request'} #{row.pr_number}",
            "",
            f"Your change is on `{row.branch}` (head `{head[:12]}`). The app's CI fails on it. Fix what fails; the files you read are the branch's, your change included.",
            "",
            "## Failed checks",
            "",
            *(failed or ["(the CI did not name the failed checks)"]),
            "",
            "## Log tail",
            "",
            *(logs or ["(no log the platform can read)"]),
            "",
            "## The change so far",
            "",
            "```diff",
            diff_of(host, target.repo, row.base_sha, head),
            "```",
            "",
            "## The original brief",
            "",
            row.brief or "",
        ]

        return "\n".join(lines)

    def _failures(self, target: Target, head: str) -> tuple[list[str], list[str]]:
        try:
            with self.fix.database.session() as db:
                runner = CiService(db, self.fix.sealer).runner_for(
                    target.organization_id, target.app, target.repo
                )

            checks = [c for c in runner.checks(head) if c.status == "failure"]
        except (ActionPlatformError, NotImplementedError):
            return [], []

        names = [f"- {c.name}" + (f": {c.url}" if c.url else "") for c in checks]
        logs: list[str] = []

        for check in checks[:MAX_FAILED]:
            if check.run is None:
                continue

            try:
                chunk = runner.log_tail(
                    check.job or target.app.ci_job or "",
                    check.run,
                    check.job,
                    LOG_BYTES,
                )
            except (ActionPlatformError, NotImplementedError):
                continue

            text, _ = tail_of(clean(chunk.text))
            logs += [f"### {check.name}", "", "```", MASKER.redact(text), "```", ""]

        return names, logs

    def _untested(self, host: Any, target: Target, number: int, sha: str) -> None:
        """Say on the pull request that it was not tested, keeping its body."""
        if not (
            isinstance(host, UpdatesPullRequests) and isinstance(host, DescribesChanges)
        ):
            return

        note = f"**Not tested:** no CI check reported on `{sha[:12]}`, and nothing ran on the platform. It stays a draft; test it before marking it ready."

        try:
            found = host.change_request(target.repo, number)

            if found is not None:
                host.update_pull_request(
                    target.repo, number, f"{found.body or ''}\n\n{note}\n"
                )
        except ActionPlatformError:
            emit(f"could not note on #{number} that it was not tested")

    def _again(self, row: AiFixRun, sha: str, why: str) -> dict[str, Any]:
        self.fix._runs(lambda r: r.checked(row.job_id, sha, now() + CHECK_EVERY))

        return {"status": WAITING, "run_id": row.job_id, "why": why}

    def _end(self, row: AiFixRun, status: str, reason: str) -> dict[str, Any]:
        self.fix._runs(lambda r: r.ended(row.job_id, status, reason))
        emit(reason)

        return {"status": status, "run_id": row.job_id, "reason": reason}


__all__ = [
    "ATTEMPT",
    "CHECK",
    "CI_WAIT",
    "NO_CHECK_WAIT",
    "CiResume",
    "check_payload",
    "diff_of",
    "queue_check",
    "verdict",
]
