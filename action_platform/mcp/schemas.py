"""The tools' answer models live with the remote client they describe; re-exported here so the MCP tools keep importing `schemas`."""

from typing import Any

from pydantic import BaseModel

from action_platform.remote.schemas import *  # noqa: F401,F403
from action_platform.remote.schemas import (
    BranchStarted,
    GitflowReport,
    HubInstallPlan,
    HubPublished,
    PullRequestOpened,
    __all__ as _all,  # noqa: F401
)


class AuditedBranch(GitflowReport):
    """A git-flow audit and what it examined: the platform's clone or a local checkout."""

    checked: str


class LocalBranchStarted(BranchStarted):
    worktree: str | None = None


class LocalWorktreeRemoved(BaseModel):
    path: str
    branch: str


class LocalPullRequestOpened(PullRequestOpened):
    existing: bool = False
    updated: bool = False
    pushed: int = 0


class Pending(BaseModel):
    """An operation the platform is still running: no handle, the resource it changes says where it stands."""

    status: str
    message: str
    approval: str | None = None


class HubFinding(BaseModel):
    rule: str
    severity: str
    message: str
    fix: str
    detail: str = ""


class HubReport(BaseModel):
    target: str
    score: int
    band: str
    minimum: int
    accepted: bool
    findings: list[HubFinding] = []


class HubPublishResult(BaseModel):
    """What publishing a package does or did: the lint verdict per target and, once sent, the version the platform stored."""

    dry_run: bool
    slug: str
    kind: str
    version: str
    previous: str | None = None
    item_id: str | None = None
    size: int
    sha256: str
    targets: list[str] = []
    reports: list[HubReport]
    published: HubPublished | None = None
    message: str


class HubInstallResult(BaseModel):
    """What installing an item plans or did: the platform's plan, where the files land and whether anything was written."""

    dry_run: bool
    plan: HubInstallPlan
    destination: str | None = None
    exists: bool = False
    command: str | None = None
    installed: bool = False
    message: str


class LocalBranchPushed(BaseModel):
    branch: str
    created: bool
    commits: list[str]


__all__ = [
    *_all,
    "HubFinding",
    "HubInstallResult",
    "HubPublishResult",
    "HubReport",
    "LocalBranchPushed",
    "LocalBranchStarted",
    "LocalPullRequestOpened",
    "Pending",
]


class NextAction(BaseModel):
    tool: str
    reason: str


class NextActions(BaseModel):
    """Where an app stands in the flow, what was read to say so, and the tools to call next."""

    stage: str
    summary: str
    actions: list[NextAction]
    also: list[str] = []
    facts: dict[str, Any] = {}
    unknown: list[str] = []
