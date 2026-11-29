"""Git-flow on an app: history, branches, releases, pull requests."""

from __future__ import annotations

from action_platform.remote.resources.base import (
    JOB_WAIT_SECONDS,
    _as,
)
from action_platform.remote.resources.jobs import JobsAPI
from action_platform.remote.schemas import (
    BranchRow,
    BranchStarted,
    CheckedOut,
    Commit,
    GitflowReport,
    IssueCreated,
    JobQueued,
    MergePreview,
    PullRequestOpened,
    PullRequestPlan,
    ReleasePreview,
    ReleaseRow,
)


class FlowAPI(JobsAPI):
    def gitflow(self, id: str) -> GitflowReport:
        return _as(GitflowReport, self._call("GET", f"projects/-/apps/{id}/gitflow"))

    def gitflow_fix_prompt(self, id: str) -> str:
        body = self._call("GET", f"projects/-/apps/{id}/gitflow/prompt")

        return str((body or {}).get("markdown", ""))

    def commits(self, id: str, limit: int = 20) -> list[Commit]:
        return _as(
            list[Commit],
            self._call("GET", f"projects/-/apps/{id}/commits", limit=limit),
        )

    def branches(self, id: str) -> list[BranchRow]:
        return _as(list[BranchRow], self._call("GET", f"projects/-/apps/{id}/branches"))

    def tags(self, id: str) -> list[str]:
        return _as(list[str], self._call("GET", f"projects/-/apps/{id}/tags"))

    def release(
        self,
        id: str,
        level: str = "patch",
        dry_run: bool = True,
        branch: str | None = None,
        component: str | None = None,
        wait: float = JOB_WAIT_SECONDS,
    ) -> ReleasePreview | JobQueued:
        """A dry run answers inline; a release runs as a job on the platform's worker, followed until it ends or `wait` seconds pass."""
        body = {
            "level": level,
            "dry_run": dry_run,
            "branch": branch,
            "component": component,
        }

        if dry_run:
            return _as(
                ReleasePreview,
                self._call("POST", f"projects/-/apps/{id}/release", body),
            )

        return self._followed(
            self._queue(f"projects/-/apps/{id}/release", body), ReleasePreview, wait
        )

    def releases(self, id: str) -> list[ReleaseRow]:
        return _as(
            list[ReleaseRow], self._call("GET", f"projects/-/apps/{id}/versions")
        )

    def start_branch(
        self, id: str, kind: str, code: str, slug: str | None, push: bool
    ) -> BranchStarted:
        return _as(
            BranchStarted,
            self._call(
                "POST",
                f"projects/-/apps/{id}/branches",
                {"kind": kind, "code": code, "slug": slug, "push": push},
            ),
        )

    def checkout(self, id: str, branch: str) -> CheckedOut:
        return _as(
            CheckedOut,
            self._call("POST", f"projects/-/apps/{id}/checkout", {"branch": branch}),
        )

    def propose_pr(
        self, id: str, base: str | None = None, title: str | None = None
    ) -> PullRequestPlan:
        return _as(
            PullRequestPlan,
            self._call(
                "GET", f"projects/-/apps/{id}/pull-request", base=base, title=title
            ),
        )

    def open_pr(
        self,
        id: str,
        base: str | None,
        title: str | None,
        body: str | None,
        draft: bool,
    ) -> PullRequestOpened:
        return _as(
            PullRequestOpened,
            self._call(
                "POST",
                f"projects/-/apps/{id}/pull-request",
                {"base": base, "title": title, "body": body, "draft": draft},
            ),
        )

    def merge_pr(
        self,
        id: str,
        number: int,
        dry_run: bool = True,
        wait: float = JOB_WAIT_SECONDS,
    ) -> MergePreview | JobQueued:
        """A dry run answers inline with the gates and the method; a merge runs as a job on the platform's worker, followed until it ends or `wait` seconds pass."""
        body = {"number": number, "dry_run": dry_run}

        if dry_run:
            return _as(
                MergePreview, self._call("POST", f"projects/-/apps/{id}/merge", body)
            )

        return self._followed(
            self._queue(f"projects/-/apps/{id}/merge", body), MergePreview, wait
        )

    def create_issue(
        self, id: str, title: str, body: str = "", labels: list[str] | None = None
    ) -> IssueCreated:
        return _as(
            IssueCreated,
            self._call(
                "POST",
                f"projects/-/apps/{id}/issues",
                {"title": title, "body": body, "labels": labels or []},
            ),
        )
