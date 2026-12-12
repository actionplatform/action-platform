from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.common import SourceCredentials


class StartBranchRequest(BaseModel):
    kind: str
    code: str
    slug: str | None = None
    push: bool = True
    credentials: SourceCredentials | None = None


class BranchResult(BaseModel):
    branch: str
    base: str
    pushed: bool
    warning: str | None = None


class CheckoutRequest(BaseModel):
    branch: str


class CheckedOut(BaseModel):
    branch: str


class PullRequestRequest(BaseModel):
    base: str | None = None
    title: str | None = None
    body: str | None = None
    draft: bool = False
    credentials: SourceCredentials | None = None


class PullRequestProposal(BaseModel):
    head: str
    base: str
    title: str
    body: str
    commits: list[str]


class PullRequestResult(BaseModel):
    number: int
    url: str


class MergeRequest(BaseModel):
    number: int
    dry_run: bool = True
    credentials: SourceCredentials | None = None


class MergeResult(BaseModel):
    number: int
    url: str
    head: str
    base: str
    sha: str
    method: str
    checked_commits: int
    problems: list[str]
    notes: list[str] = Field(default_factory=list)
    ok: bool
    dry_run: bool
    merged: bool
    merge_sha: str | None = None


class NewIssueRequest(BaseModel):
    title: str = Field(min_length=1, max_length=256)
    body: str = Field("", max_length=65536)
    labels: list[str] = Field(default_factory=list, max_length=20)
    credentials: SourceCredentials | None = None


class NewIssueResult(BaseModel):
    number: int
    url: str


class PushBranchRequest(BaseModel):
    branch: str
    bundle: str = Field(max_length=1_900_000)
    pull_request: bool = False
    title: str | None = None
    body: str | None = None
    draft: bool = False
    credentials: SourceCredentials | None = None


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
