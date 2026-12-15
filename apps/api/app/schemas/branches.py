"""Branches of an app as its code host knows them, and the pruning of the merged ones."""

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import UtcDateTime

PrState = Literal["open", "merged", "closed", "none"]


class BranchStatus(BaseModel):
    name: str
    sha: str
    date: UtcDateTime | None = None
    ahead: int
    pr_state: PrState
    pr_number: int | None = None
    tip_is_pr_head: bool | None = None
    protected: bool
    default: bool
    bump_only: bool = False
    kind: str | None = None
    problem: str | None = None
    stable: bool = False


class PruneRequest(BaseModel):
    dry_run: bool = Field(
        True, description="List what would be deleted; false deletes it"
    )
    include_closed: bool = Field(
        False,
        description="Also delete the branches of closed unmerged pull requests whose tip is the pull request head",
    )
    older_than_days: int | None = Field(
        None,
        ge=0,
        description="With include_closed, only closed branches whose last commit is at least this many days old",
    )


class PruneItem(BaseModel):
    branch: str
    sha: str
    pr_number: int | None = None
    kind: Literal["closed", "merged"]
    reason: str


class AppPrune(BaseModel):
    app_id: str
    app: str
    branches: list[PruneItem] = []
    deleted: list[str] = []
    failed: dict[str, str] = {}
    error: str | None = None


class Prune(BaseModel):
    dry_run: bool
    total: int
    apps: list[AppPrune]
