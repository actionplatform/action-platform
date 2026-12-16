from __future__ import annotations

from pydantic import BaseModel

from app.schemas.common import SourceCredentials, SourceSpec


class CloudRequest(BaseModel):
    target: str
    source: SourceSpec | str | None = None


class ServiceRequest(BaseModel):
    name: str
    provider: str | None = None
    source: SourceSpec | str | None = None


class AppConfigBody(BaseModel):
    content: str
    mirrored: bool | None = None
    file: str | None = None
    omitted: list[str] = []


class Changes(BaseModel):
    files: list[str]
    clean: bool


class CommitBranch(BaseModel):
    kind: str
    code: str
    slug: str | None = None


class CommitPullRequest(BaseModel):
    number: int
    url: str


class CommitRequest(BaseModel):
    message: str
    push: bool = True
    branch: CommitBranch | None = None
    pull_request: bool = False
    direct: bool = False
    credentials: SourceCredentials | None = None


class CommitResult(BaseModel):
    sha: str
    branch: str
    pushed: bool
    pull_request: CommitPullRequest | None = None
