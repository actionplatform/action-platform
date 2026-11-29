"""Change runs: what starts one, how it stands, the merge of its pull request, and the organization's default mode."""

from typing import Literal

from pydantic import BaseModel

from app.schemas.activity import MergeResult
from app.schemas.common import UtcDateTime

ChangeMode = Literal["automatic", "manual"]
ChangeStatus = Literal[
    "queued",
    "running",
    "waiting_ci",
    "releasing",
    "deploying",
    "open",
    "blocked",
    "failed",
    "done",
]


class ChangeRunRequest(BaseModel):
    mode: ChangeMode | None = None
    overlay: str | None = None
    release: bool = False
    scope: str | None = None


class ChangeRef(BaseModel):
    number: int
    url: str


class ChangeEvent(BaseModel):
    at: str
    step: str
    detail: str = ""


class ChangeRunView(BaseModel):
    id: str
    mode: ChangeMode
    status: ChangeStatus
    reason: str | None = None
    title: str
    overlay: str | None = None
    files: list[str]
    base: str
    branch: str
    head_sha: str
    merge_sha: str
    issue: ChangeRef | None = None
    pull_request: ChangeRef | None = None
    release: bool
    scope: str | None = None
    release_tag: str | None = None
    release_job: str | None = None
    deploy_job: str | None = None
    mergeable: bool
    events: list[ChangeEvent]
    created_at: UtcDateTime
    finished_at: UtcDateTime | None = None


class ChangeRunList(BaseModel):
    default_mode: ChangeMode
    items: list[ChangeRunView]


class ChangeMergeRequest(BaseModel):
    dry_run: bool = True


class ChangeMerge(BaseModel):
    plan: MergeResult
    run: ChangeRunView


class ChangeFlowSetting(BaseModel):
    mode: ChangeMode
