from __future__ import annotations

from pydantic import BaseModel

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
    ok: bool
    dry_run: bool
    merged: bool
    merge_sha: str | None = None
