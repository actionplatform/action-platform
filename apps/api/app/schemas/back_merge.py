"""Back-merge: the pull request that brings the stable branch back into develop, the Sync develop preview, and the organization's mode."""

from typing import Literal

from pydantic import BaseModel

from app.schemas.apps import MissingCommit
from app.schemas.common import UtcDateTime

BackMergeMode = Literal["auto", "manual"]
BackMergeStatus = Literal["waiting", "pending", "merged", "closed", "failed"]


class BackMergeView(BaseModel):
    id: str
    status: BackMergeStatus
    mode: BackMergeMode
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


class BackMergeState(BaseModel):
    back_merge: BackMergeView | None = None


class SyncDevelopRequest(BaseModel):
    dry_run: bool = True


class SyncDevelopPreview(BaseModel):
    dry_run: bool = True
    stable: str | None = None
    develop: bool
    mode: BackMergeMode
    behind: list[MissingCommit] = []
    branch: str | None = None
    open: BackMergeView | None = None
    job: str | None = None
    poll: str | None = None


class BackMergeSetting(BaseModel):
    mode: BackMergeMode
