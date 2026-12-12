"""The tool calls that follow a release, or a release refused, named so a caller acts on them without reading the platform."""

from collections.abc import Collection

from action_platform.core.flow.gitflow import STABLE

DEVELOP = "develop"


def stable_of(branches: Collection[str]) -> str:
    """The repository's stable branch among `branches`: main, else master; main when neither is there."""
    return next((b for b in STABLE if b in branches), STABLE[0])


def promotion(stable: str) -> str:
    """Develop reaches the stable branch through a pull request merged with a merge commit; the stable release is cut after it."""
    return (
        f"promote {DEVELOP} into {stable}: "
        f"branches_checkout(branch='{DEVELOP}'), "
        f"pull_requests_propose(base='{stable}'), "
        f"pull_requests_open(base='{stable}'), "
        "pull_requests_merge(number=<its number>, dry_run=false), "
        f"then releases_create(branch='{stable}', dry_run=false). "
        f"The merge into {stable} and the stable release queue the back-merge into {DEVELOP}; an rc release does not"
    )


def after_released(branch: str, branches: Collection[str]) -> str:
    """What to do when `branch` has nothing new since its last tag."""
    stable = stable_of(branches)

    if branch == DEVELOP:
        return promotion(stable)

    if branch in STABLE and DEVELOP in branches:
        return f"{stable} has no commit since that tag; what waits on {DEVELOP} gets there by a promotion: {promotion(stable)}"

    return f"merge a pull request into {branch}, then releases_create(branch='{branch}') again"


def after_release(
    branch: str, prerelease: bool, branches: Collection[str]
) -> str | None:
    """What follows a release from `branch`: the promotion after an rc on develop, the back-merge after a stable release when develop exists."""
    if prerelease:
        return promotion(stable_of(branches)) if branch == DEVELOP else None

    if DEVELOP in branches:
        return f"the stable release queues the back-merge of {branch} into {DEVELOP}; branches_sync(dry_run=true) shows what it carries"

    return None
