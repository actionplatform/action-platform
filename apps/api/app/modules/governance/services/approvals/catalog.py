"""The actions a policy covers, which of them the platform holds for an approval today, and their defaults."""

from __future__ import annotations

from dataclasses import dataclass

from action_platform.core.scopes import CRITICALITIES

APPROVER_ROLES = ("maintainer", "deployer", "developer")
MAX_REQUIRED = 3
MAX_EXPIRES_HOURS = 24 * 30
DAY = 24


@dataclass(frozen=True)
class Action:
    id: str
    kind: str
    label: str
    hint: str
    enforced: bool
    expires_hours: int


ACTIONS = (
    Action(
        "deploy_critical",
        "deploy",
        "Deploy to critical scopes",
        "A deploy to a scope of criticality critical",
        True,
        DAY,
    ),
    Action(
        "deploy_high_medium",
        "deploy",
        "Deploy to high and medium scopes",
        "A deploy to a scope of criticality high or medium",
        True,
        2 * DAY,
    ),
    Action(
        "deploy_test_low",
        "deploy",
        "Deploy to test and low scopes",
        "A deploy to a scope of criticality test or low",
        True,
        2 * DAY,
    ),
    Action(
        "rollback",
        "rollback",
        "Rollback",
        "A deploy of a release older than the one the scope runs",
        True,
        2 * DAY,
    ),
    Action(
        "release",
        "release",
        "Release",
        "Create a version and a tag",
        True,
        2 * DAY,
    ),
    Action(
        "merge",
        "merge",
        "Merge to the default branch",
        "Promotion and hotfix pull requests",
        True,
        2 * DAY,
    ),
    Action(
        "team_membership",
        "team_membership",
        "Team membership changes",
        "Add a member, change a team role, remove a member, assign a project's team",
        True,
        7 * DAY,
    ),
    Action(
        "app_settings",
        "app_settings",
        "App settings changes",
        "Scopes, deploy targets, branch protection",
        True,
        7 * DAY,
    ),
    Action(
        "repo_settings",
        "repo_settings",
        "Repository settings changes",
        "Turn repository settings on or off on the organization's code host, such as deleting head branches on merge",
        True,
        7 * DAY,
    ),
)
BY_ID = {a.id: a for a in ACTIONS}
ACTION_IDS = tuple(BY_ID)
SHORT_LIVED = ("critical", "high")


def deploy_action(criticality: str, rollback: bool = False) -> str:
    """The policy row a deploy to a scope of `criticality` answers to; a rollback has its own."""
    if rollback:
        return "rollback"

    if criticality == "critical":
        return "deploy_critical"

    if criticality in ("high", "medium"):
        return "deploy_high_medium"

    return "deploy_test_low"


def criticalities_of(action: str) -> tuple[str | None, ...]:
    """The scope criticalities a request for `action` can carry: the deploy rows each cover theirs, a rollback any, the other actions none."""
    found = {
        "deploy_critical": ("critical",),
        "deploy_high_medium": ("high", "medium"),
        "deploy_test_low": ("test", "low"),
        "rollback": CRITICALITIES,
    }

    return found.get(action, (None,))


def default_hours(action: str, criticality: str | None) -> int:
    """24 h on a critical or high scope for a deploy or rollback, the action's default otherwise."""
    if BY_ID[action].kind in ("deploy", "rollback") and criticality in SHORT_LIVED:
        return DAY

    return BY_ID[action].expires_hours


def expires_hours(action: str, criticality: str | None, *chosen: int | None) -> int:
    """How long a request stays open: the shortest of what each policy layer chose, a layer choosing nothing counting as the default."""
    default = default_hours(action, criticality)

    return min([c or default for c in chosen] or [default])
