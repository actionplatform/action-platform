"""The tools' answer models live with the remote client they describe; re-exported here so the MCP tools keep importing `schemas`."""

from action_platform.remote.schemas import *  # noqa: F401,F403
from action_platform.remote.schemas import (
    BranchStarted,
    __all__ as _all,  # noqa: F401
)


class LocalBranchStarted(BranchStarted):
    worktree: str | None = None


__all__ = [*_all, "LocalBranchStarted"]
