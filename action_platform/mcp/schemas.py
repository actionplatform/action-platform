"""The tools' answer models live with the remote client they describe; re-exported here so the MCP tools keep importing `schemas`."""

from pydantic import BaseModel

from action_platform.remote.schemas import *  # noqa: F401,F403
from action_platform.remote.schemas import (
    BranchStarted,
    PullRequestOpened,
    __all__ as _all,  # noqa: F401
)


class LocalBranchStarted(BranchStarted):
    worktree: str | None = None


class LocalPullRequestOpened(PullRequestOpened):
    existing: bool = False
    updated: bool = False
    pushed: int = 0


class LocalBranchPushed(BaseModel):
    branch: str
    created: bool
    commits: list[str]


__all__ = [*_all, "LocalBranchPushed", "LocalBranchStarted", "LocalPullRequestOpened"]
