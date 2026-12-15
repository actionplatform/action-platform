"""Where an app stands in the flow (issue, branch, pull request, release, readiness, deploy) and the tools that move it on."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field
from enum import Enum


class Stage(str, Enum):
    NO_BRANCH = "no_branch"
    BRANCH_STARTED = "branch_started"
    BRANCH_WITH_CHANGES = "branch_with_changes"
    PULL_REQUEST_OPEN = "pull_request_open"
    PULL_REQUEST_MERGED = "pull_request_merged"
    RELEASE_CUT = "release_cut"
    READINESS_BLOCKED = "readiness_blocked"
    FROZEN = "frozen"
    WAITING_APPROVAL = "waiting_approval"
    DEPLOYED = "deployed"


@dataclass(frozen=True)
class Facts:
    """What was read about an app. A fact that could not be read is None (or empty) and the stages that need it are skipped."""

    branch: str | None = None
    default_branch: str | None = None
    clean: bool | None = None
    ahead: int | None = None
    pull_request: int | None = None
    pull_request_state: str | None = None
    unreleased_merge: bool = False
    last_release: str | None = None
    deployed: bool | None = None
    blocked: tuple[str, ...] = ()
    frozen: tuple[str, ...] = ()
    waiting: tuple[str, ...] = ()

    @property
    def on_work_branch(self) -> bool:
        return bool(
            self.branch and self.default_branch and self.branch != self.default_branch
        )

    @property
    def undeployed(self) -> bool:
        return bool(self.last_release) and self.deployed is False


@dataclass(frozen=True)
class Action:
    tool: str
    reason: str


@dataclass(frozen=True)
class Assessment:
    stage: Stage
    summary: str
    actions: list[Action]
    also: list[Stage] = field(default_factory=list)


ACTIONS: dict[Stage, tuple[Action, ...]] = {
    Stage.NO_BRANCH: (
        Action("branches_issue", "open the issue when the work has none"),
        Action("branches_start", "start the branch from the issue's number"),
    ),
    Stage.BRANCH_STARTED: (
        Action("branches_commit", "commit the first change on the branch"),
        Action("branches_audit", "check the branch name and commits against git-flow"),
    ),
    Stage.BRANCH_WITH_CHANGES: (
        Action("branches_audit", "check the branch name and commits against git-flow"),
        Action("branches_commit", "commit what changed"),
        Action("branches_push", "push the commits made on this machine"),
        Action("pull_requests_propose", "preview the pull request before opening it"),
    ),
    Stage.PULL_REQUEST_OPEN: (
        Action("pipelines_checks", "see whether CI is green on the pull request"),
        Action("pull_requests_merge", "merge it, as a dry run first, once CI is green"),
    ),
    Stage.PULL_REQUEST_MERGED: (
        Action("releases_create", "cut the release, as a dry run first"),
        Action("branches_sync", "bring develop up to date with the merge"),
    ),
    Stage.RELEASE_CUT: (
        Action("releases_readiness", "see which scopes the release can reach"),
        Action("deployments_readiness", "see whether the release can reach a scope"),
        Action("deployments_create", "deploy it, as a dry run first"),
    ),
    Stage.READINESS_BLOCKED: (
        Action("releases_prompt", "read the brief that fixes the failed checks"),
        Action("releases_recheck", "check again once they are fixed"),
        Action("deployments_readiness", "read the failed checks and their fixes"),
    ),
    Stage.FROZEN: (
        Action("deployments_freezes", "read the freeze window and when it ends"),
        Action(
            "releases_create", "cut a hotfix release, the only kind a freeze lets pass"
        ),
    ),
    Stage.WAITING_APPROVAL: (
        Action(
            "deployments_approvals", "see who has to decide and what they were shown"
        ),
        Action("deployments_decide", "decide it when you are one of the approvers"),
    ),
    Stage.DEPLOYED: (
        Action("apps_diagnose", "check the health of what is deployed"),
        Action("branches_start", "start the next piece of work"),
    ),
}

SUMMARIES: dict[Stage, str] = {
    Stage.NO_BRANCH: "No work in progress: the app sits on its default branch.",
    Stage.BRANCH_STARTED: "A work branch exists and carries no change yet.",
    Stage.BRANCH_WITH_CHANGES: "A work branch has changes that are not in a pull request.",
    Stage.PULL_REQUEST_OPEN: "A pull request is open for the branch.",
    Stage.PULL_REQUEST_MERGED: "A pull request was merged and no release has been cut since.",
    Stage.RELEASE_CUT: "A release was cut and is not deployed everywhere yet.",
    Stage.READINESS_BLOCKED: "The newest release is blocked for a scope: deploying it there would fail.",
    Stage.FROZEN: "A freeze holds the deploy of the newest release.",
    Stage.WAITING_APPROVAL: "An approval request waits for a decision before something runs.",
    Stage.DEPLOYED: "The newest release is deployed and nothing else is in progress.",
}


def stages_of(facts: Facts) -> list[Stage]:
    """Every stage the facts put the app in, the one to act on first first."""
    found: list[Stage] = []

    if facts.waiting:
        found.append(Stage.WAITING_APPROVAL)

    if facts.frozen and facts.undeployed:
        found.append(Stage.FROZEN)

    if facts.blocked and facts.undeployed:
        found.append(Stage.READINESS_BLOCKED)

    if facts.unreleased_merge:
        found.append(Stage.PULL_REQUEST_MERGED)

    if facts.undeployed:
        found.append(Stage.RELEASE_CUT)

    if facts.pull_request_state == "open":
        found.append(Stage.PULL_REQUEST_OPEN)

    if facts.on_work_branch and facts.pull_request_state != "open":
        changed = facts.clean is False or bool(facts.ahead)
        found.append(Stage.BRANCH_WITH_CHANGES if changed else Stage.BRANCH_STARTED)

    if facts.last_release and facts.deployed:
        found.append(Stage.DEPLOYED)

    if not found:
        found.append(Stage.NO_BRANCH)

    return list(dict.fromkeys(found))


def assess(facts: Facts, tools: Collection[str]) -> Assessment:
    """The stage of the flow the app is in and the tools that serve it, as far as the server serves them."""
    found = stages_of(facts)
    stage = found[0]
    actions = [a for a in ACTIONS[stage] if a.tool in tools]

    return Assessment(stage, SUMMARIES[stage], actions, found[1:])
