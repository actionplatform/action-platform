"""Git-flow on an app: history, branches, releases, pull requests."""

from __future__ import annotations

import base64

from action_platform.remote.resources.base import (
    JOB_WAIT_SECONDS,
    _as,
    _held,
    in_session,
)
from action_platform.remote.resources.jobs import JobsAPI
from action_platform.remote.schemas import (
    ApprovalHeld,
    BackMergeOpened,
    BackMergeView,
    BranchPushed,
    BranchRow,
    BranchStarted,
    CheckedOut,
    Commit,
    GitflowReport,
    IssueCreated,
    JobQueued,
    MergePreview,
    Prune,
    PullRequestOpened,
    PullRequestPage,
    PullRequestPlan,
    ReleasePreview,
    ReleaseRow,
    SyncDevelopPreview,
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

    def branches(
        self, project: str, app: str, organization: str | None = None
    ) -> list[BranchRow]:
        return _as(
            list[BranchRow],
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/branch-status",
                None,
                organization,
            ),
        )

    def prune_branches(
        self,
        project: str | None = None,
        app: str | None = None,
        dry_run: bool = True,
        include_closed: bool = False,
        older_than_days: int | None = None,
        organization: str | None = None,
    ) -> Prune:
        path = (
            f"projects/{project}/apps/{app}/branches/prune"
            if project and app
            else "branches/prune"
        )

        return _as(
            Prune,
            self._call(
                "POST",
                path,
                {
                    "dry_run": dry_run,
                    "include_closed": include_closed,
                    "older_than_days": older_than_days,
                },
                organization,
            ),
        )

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
        """A dry run answers inline; a release runs as a job on the platform's worker, followed until it ends or `wait` seconds pass. A release the approval policy holds answers at once with the job, `approval` and `message`."""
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

        queued = self._queue(f"projects/-/apps/{id}/release", body)

        if queued.approval:
            return queued

        return self._followed(queued, ReleasePreview, wait)

    def releases(self, id: str) -> list[ReleaseRow]:
        return _as(
            list[ReleaseRow], self._call("GET", f"projects/-/apps/{id}/versions")
        )

    def start_branch(
        self,
        id: str,
        kind: str,
        code: str,
        slug: str | None,
        push: bool,
        session_id: str | None = None,
    ) -> BranchStarted:
        return _as(
            BranchStarted,
            self._call(
                "POST",
                f"projects/-/apps/{id}/branches",
                in_session(
                    {"kind": kind, "code": code, "slug": slug, "push": push},
                    session_id,
                ),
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
        session_id: str | None = None,
    ) -> PullRequestOpened:
        return _as(
            PullRequestOpened,
            self._call(
                "POST",
                f"projects/-/apps/{id}/pull-request",
                in_session(
                    {"base": base, "title": title, "body": body, "draft": draft},
                    session_id,
                ),
            ),
        )

    def pull_requests(
        self,
        project: str,
        app: str,
        head: str | None = None,
        per: int = 10,
        organization: str | None = None,
    ) -> PullRequestPage:
        return _as(
            PullRequestPage,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/pull-requests",
                None,
                organization,
                per=per,
                head=head,
            ),
        )

    def merge_pr(
        self,
        id: str,
        number: int,
        dry_run: bool = True,
        wait: float = JOB_WAIT_SECONDS,
        session_id: str | None = None,
    ) -> MergePreview | JobQueued | ApprovalHeld:
        """A dry run answers inline with the gates and the method; a merge runs as a job on the platform's worker, followed until it ends or `wait` seconds pass. A merge the approval policy holds answers at once with the job, `approval` and `message`, or, for a pull request the platform had not imported, once its job opened the request, with `ApprovalHeld`."""
        body = in_session({"number": number, "dry_run": dry_run}, session_id)

        if dry_run:
            return _as(
                MergePreview, self._call("POST", f"projects/-/apps/{id}/merge", body)
            )

        queued = self._queue(f"projects/-/apps/{id}/merge", body)

        if queued.approval:
            return queued

        found = self._followed(queued, MergePreview, wait)

        if isinstance(found, MergePreview):
            return _held(found.model_dump()) or found

        return found

    def sync_develop(
        self,
        id: str,
        dry_run: bool = True,
        wait: float = JOB_WAIT_SECONDS,
        organization: str | None = None,
    ) -> SyncDevelopPreview | BackMergeOpened | JobQueued:
        """A dry run answers inline with what develop lacks of the stable branch; otherwise the `back_merge` job that opens the sync pull request, followed until it ends or `wait` seconds pass."""
        path = f"projects/-/apps/{id}/sync-develop"

        if dry_run:
            return _as(
                SyncDevelopPreview,
                self._call("POST", path, {"dry_run": True}, organization),
            )

        return self._followed(
            self._queue(path, {"dry_run": False}, organization),
            BackMergeOpened,
            wait,
        )

    def back_merge(self, id: str) -> BackMergeView | None:
        body = self._call("GET", f"projects/-/apps/{id}/back-merge") or {}
        found = body.get("back_merge")

        return _as(BackMergeView, found) if found else None

    def create_issue(
        self,
        id: str,
        title: str,
        body: str = "",
        labels: list[str] | None = None,
        session_id: str | None = None,
    ) -> IssueCreated:
        return _as(
            IssueCreated,
            self._call(
                "POST",
                f"projects/-/apps/{id}/issues",
                in_session(
                    {"title": title, "body": body, "labels": labels or []}, session_id
                ),
            ),
        )

    def push_branch(
        self,
        id: str,
        branch: str,
        bundle: bytes,
        pull_request: bool = False,
        title: str | None = None,
        body: str | None = None,
        draft: bool = False,
        wait: float = JOB_WAIT_SECONDS,
        session_id: str | None = None,
    ) -> BranchPushed | JobQueued:
        """Hand the branch's new commits, as a git bundle, to the platform, which checks git-flow and pushes them with its credentials as a job; with `pull_request` the same job opens the pull request or updates the one already open."""
        return self._followed(
            self._queue(
                f"projects/-/apps/{id}/push",
                in_session(
                    {
                        "branch": branch,
                        "bundle": base64.b64encode(bundle).decode(),
                        "pull_request": pull_request,
                        "title": title,
                        "body": body,
                        "draft": draft,
                    },
                    session_id,
                ),
            ),
            BranchPushed,
            wait,
        )
