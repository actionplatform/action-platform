"""How a release reaches a protected branch: on `release/<version>`, through a pull request whose checks pass, merged by the host with the method git-flow gives a release branch (`[gitflow.merge]`); the tag goes on the merge commit. Nothing is ever pushed to the protected branch itself."""

from __future__ import annotations

import time
from collections.abc import Callable

from action_platform.abc.source_host import LandsPullRequests, MergesPullRequests
from action_platform.core.exception import ReleaseError
from action_platform.core.flow import gitflow
from action_platform.runtime.logging import logger

WAIT = 3600.0
EVERY = 15.0
SETTLE = 8
REFUSED = {
    "failure": "checks failed on the release pull request #{number}",
    "required": "the release pull request #{number} needs approving reviews",
    "changes_requested": "a reviewer requested changes on the release pull request #{number}",
}


def protected(branch: str) -> bool:
    """Whether git-flow forbids a direct commit on `branch`, so a release reaches it only through a pull request."""
    return branch in gitflow.current().protected


def release_branch(component: str, version: str) -> str:
    return f"release/{component}-{version}" if component else f"release/{version}"


def steps(base: str, through: str | None, tag: str) -> list[str]:
    """What a release does, in order, for a dry run to show."""
    if through is None:
        return [
            f"commit the version bump and changelog on {base}",
            f"tag {tag} and publish the release",
        ]

    return [
        f"check that the rules of {base} let the platform merge a pull request",
        f"create {through} from {base} with the version bump and changelog",
        f"open a pull request {through} → {base}",
        "wait for its checks to pass",
        f"merge it into {base} with the method git-flow gives {through}",
        f"tag the merge commit {tag} and publish the release",
        f"delete {through}",
    ]


class Landing:
    """Merges a release's pull request once the host lets it: waits for its checks, refuses a failed check or a rule the platform cannot meet, never bypasses one."""

    def __init__(
        self,
        host: object,
        configured: dict[str, str] | None = None,
        wait: float = WAIT,
        every: float = EVERY,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not (
            isinstance(host, MergesPullRequests) and isinstance(host, LandsPullRequests)
        ):
            raise ReleaseError(
                "a release reaches a protected branch through a pull request, and this code host cannot merge one through its API: release from another branch or merge by hand"
            )

        self.host = host
        self.merges: MergesPullRequests = host
        self.repo: str = getattr(host, "repo", "")
        self.configured = configured
        self.wait = wait
        self.every = every
        self.sleep = sleep

    def check(self, base: str) -> None:
        """Refuse before anything is written when the rules of `base` ask for what the platform cannot give."""
        missing = self.host.merge_rules(base)

        if missing:
            raise ReleaseError(
                f"the rules of {base} require {', '.join(missing)}: the platform cannot merge the release pull request alone, and it never bypasses them"
            )

    def land(self, number: int) -> str:
        """The merge commit of pull request `number`, merged once its checks pass."""
        deadline = time.monotonic() + self.wait
        unreported = 0

        while True:
            pr = self.merges.pull_request(self.repo, number)

            if pr.state != "open":
                raise ReleaseError(
                    f"the release pull request #{number} is {pr.state}: nothing was tagged"
                )

            if pr.draft:
                raise ReleaseError(f"the release pull request #{number} is a draft")

            refused = REFUSED.get(pr.checks or "") or REFUSED.get(pr.reviews or "")

            if refused:
                raise ReleaseError(refused.format(number=number))

            if pr.checks is None:
                unreported += 1

            if pr.checks == "success" or unreported >= SETTLE:
                method = gitflow.merge_method(pr.head, self.configured)
                logger.info(
                    "merging the release pull request #%s with %s", number, method
                )

                return self.merges.merge_pull_request(
                    self.repo, number, method, pr.sha
                ).sha

            logger.info(
                "waiting for the checks of the release pull request #%s", number
            )

            if time.monotonic() >= deadline:
                raise ReleaseError(
                    f"the checks of the release pull request #{number} did not pass within {int(self.wait)}s"
                )

            self.sleep(self.every)
