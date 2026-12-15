"""Git-flow: rules, branches, pull requests, commits, releases."""

from __future__ import annotations

from pydantic import BaseModel

from action_platform.remote.schemas.base import Open, UtcDateTime


class GitflowRules(BaseModel):
    kinds: list[str]
    protected: list[str]
    base: dict[str, list[str]]
    merge_into: dict[str, str]
    branch_name: str
    commit: str
    exceptions_on_protected: list[str]


class CheckedOut(BaseModel):
    branch: str


class BranchStarted(BaseModel):
    branch: str
    base: str
    pushed: bool
    warning: str | None = None


class MissingCommit(BaseModel):
    sha: str
    subject: str


class GitflowReport(BaseModel):
    branch: str
    ok: bool
    checked_commits: int
    problems: list[str]
    stable: str | None = None
    behind: list[MissingCommit] = []
    hooks: list[str] = []


class BackMergeView(Open):
    id: str
    status: str
    mode: str
    trigger: str
    stable: str
    ref: str
    branch: str
    reason: str | None = None
    missing: list[MissingCommit] = []
    pr_number: int | None = None
    pr_url: str | None = None
    merge_sha: str | None = None
    created_at: UtcDateTime
    updated_at: UtcDateTime


class SyncDevelopPreview(Open):
    dry_run: bool
    stable: str | None = None
    develop: bool
    mode: str
    behind: list[MissingCommit] = []
    branch: str | None = None
    open: BackMergeView | None = None


class BackMergeOpened(Open):
    status: str
    id: str | None = None
    pr_number: int | None = None
    reason: str | None = None


class PullRequestPlan(BaseModel):
    head: str
    base: str
    title: str
    body: str
    commits: list[str]


class PullRequestOpened(BaseModel):
    number: int
    url: str


class PushedPullRequest(BaseModel):
    number: int
    url: str
    existing: bool = False
    updated: bool = False


class BranchPushed(BaseModel):
    branch: str
    created: bool
    commits: list[str]
    pull_request: PushedPullRequest | None = None


class MergePreview(Open):
    number: int
    url: str
    head: str
    base: str
    sha: str
    method: str
    problems: list[str]
    notes: list[str] = []
    ok: bool
    dry_run: bool
    merged: bool
    merge_sha: str | None = None


class PullRequestRow(BaseModel):
    id: str
    number: int
    title: str
    url: str
    author: str | None = None
    head: str
    base: str
    state: str
    draft: bool
    created_at: UtcDateTime
    updated_at: UtcDateTime
    merged_at: UtcDateTime | None = None
    source: str


class PullRequestPage(BaseModel):
    items: list[PullRequestRow]
    total: int
    page: int
    per: int


class IssueCreated(BaseModel):
    number: int
    url: str


class ReleasePlan(BaseModel):
    current: str
    next: str
    changelog: str
    dry_run: bool
    steps: list[str] = []
    pull_request: str | None = None
    warnings: list[str] = []


class Commit(Open):
    sha: str
    subject: str
    author: str | None = None
    date: str | None = None


class BranchRow(Open):
    name: str
    date: str | None = None
    kind: str | None = None
    protected: bool = False
    stable: bool = False
    problem: str | None = None
    sha: str | None = None
    ahead: int | None = None
    pr_state: str | None = None
    pr_number: int | None = None
    tip_is_pr_head: bool | None = None
    default: bool = False


class PruneItem(Open):
    branch: str
    sha: str
    pr_number: int | None = None
    kind: str
    reason: str


class AppPrune(Open):
    app_id: str
    app: str
    branches: list[PruneItem] = []
    deleted: list[str] = []
    failed: dict[str, str] = {}
    error: str | None = None


class Prune(Open):
    dry_run: bool
    total: int
    apps: list[AppPrune] = []


class ReleaseRow(Open):
    tag: str
    version: str
    date: str | None = None
    sha: str | None = None
    subject: str | None = None
    prerelease: bool = False
    latest: bool = False


class ReleasePreview(Open):
    current: str
    next: str
    changelog: str
    branch: str | None = None
    prerelease: bool = False
    dry_run: bool
    steps: list[str] = []
    pull_request: str | None = None
    warnings: list[str] = []
    next_step: str | None = None
