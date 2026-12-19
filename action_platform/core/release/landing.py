"""How a release reaches a protected branch: on `release/<version>`, through a pull request merged once the gates of `pull_requests_merge` (`core.flow.hosted.merge`) pass, with the method git-flow gives a release branch (`[gitflow.merge]`); the tag goes on the merge commit. Nothing is ever pushed to the protected branch itself."""

from __future__ import annotations

import subprocess
import time
from collections.abc import Callable

from action_platform.abc.source_host import (
    LandsPullRequests,
    MergesPullRequests,
    ReadsRepository,
)
from action_platform.core.exception import ActionPlatformError, ReleaseError
from action_platform.core.files import CHANGELOG_FILE
from action_platform.core.flow import gitflow
from action_platform.core.flow.hosted import merge
from action_platform.core.flow.hosted.remote import RemoteRefs
from action_platform.runtime.logging import logger

WAIT = 3600.0
EVERY = 15.0
SETTLE = 8
DROP_ATTEMPTS = 3
DROP_WAIT = 2.0


def protected(branch: str) -> bool:
    """Whether git-flow forbids a direct commit on `branch`, so a release reaches it only through a pull request."""
    return branch in gitflow.current().protected


def release_branch(component: str, version: str) -> str:
    return f"release/{component}-{version}" if component else f"release/{version}"


def differs(
    read: Callable[[str], str | None], bumped: dict[str, str], version: str
) -> list[str]:
    """The paths where a `release/<version>` branch left by an earlier run does not hold the bump planned now: each version file must be the same, and the changelog must name the version."""
    found = []

    for path, text in bumped.items():
        there = read(path)

        if path.rsplit("/", 1)[-1] == CHANGELOG_FILE:
            if there is None or version not in there:
                found.append(path)
        elif there != text:
            found.append(path)

    return found


def resumed(branch: str, paths: list[str]) -> ReleaseError:
    return ReleaseError(
        f"{branch} already exists and does not hold this release's bump ({', '.join(paths)}): delete it or release another version"
    )


def steps(base: str, through: str | None, tag: str) -> list[str]:
    """What a release does, in order, for a dry run to show."""
    if through is None:
        return [
            f"commit the version bump and changelog on {base}",
            f"tag {tag} and publish the release",
        ]

    return [
        f"check that the rules of {base} let the platform merge a pull request",
        f"create {through} from {base} with the version bump and changelog, or continue from it when an earlier run left it with the same bump",
        f"open a pull request {through} → {base}",
        "wait for its checks to pass",
        f"merge it into {base} with the method git-flow gives {through}",
        f"tag the merge commit {tag} and publish the release",
        f"delete {through}",
    ]


class Landing:
    """Merges a release's pull request through the gates every platform merge passes: waits while CI runs, refuses any other failed gate or a rule the platform cannot meet, never bypasses one."""

    def __init__(
        self,
        host: object,
        configured: dict[str, str] | None = None,
        refs: RemoteRefs | None = None,
        wait: float = WAIT,
        every: float = EVERY,
        sleep: Callable[[float], None] = time.sleep,
        ci_required: bool = True,
    ) -> None:
        if not (
            isinstance(host, MergesPullRequests)
            and isinstance(host, LandsPullRequests)
            and isinstance(host, ReadsRepository)
        ):
            raise ReleaseError(
                "a release reaches a protected branch through a pull request, and this code host cannot merge one through its API: release from another branch or merge by hand"
            )

        self.host = host
        self.merges: MergesPullRequests = host
        self.reader: ReadsRepository = host
        self.repo: str = getattr(host, "repo", "")
        self.configured = configured
        self.refs = refs
        self.wait = wait
        self.every = every
        self.sleep = sleep
        self.ci_required = ci_required

    def check(self, base: str) -> None:
        """Refuse before anything is written when the rules of `base` ask for what the platform cannot give."""
        missing = self.host.merge_rules(base)

        if missing:
            raise ReleaseError(
                f"the rules of {base} require {', '.join(missing)}: the platform cannot merge the release pull request alone, and it never bypasses them"
            )

    def unreadable(self, base: str) -> str | None:
        """The warning for a base whose rules the host cannot show, None when they were read."""
        self.host.merge_rules(base)

        if base not in getattr(self.host, "unreadable_rules", ()):
            return None

        return f"the rules of {base} cannot be read on this plan (the host answered that branch rules need an upgrade); the release goes ahead as if there are none"

    def drop(self, branch: str) -> str | None:
        """Delete `branch` once the release is merged and tagged, asking again when the host refuses; None when it is gone, otherwise why it stays, for the release to report: a release that is merged, tagged and published is not failed for it."""
        reason = ""

        for attempt in range(DROP_ATTEMPTS):
            try:
                self.host.delete_branch(branch)
            except (ActionPlatformError, subprocess.CalledProcessError, OSError) as e:
                reason = str(e)

                if attempt + 1 < DROP_ATTEMPTS:
                    self.sleep(DROP_WAIT)

                continue

            return None

        message = f"{branch} is merged and tagged but was not deleted: {reason}"
        logger.warning("%s", message)

        return message

    def land(self, number: int) -> str:
        """The merge commit of pull request `number`, merged once its gates pass; CI still running, or not reported yet, is waited for."""
        deadline = time.monotonic() + self.wait
        unreported = 0

        while True:
            pr = self.merges.pull_request(self.repo, number)
            refs = self.refs or RemoteRefs(
                branches={pr.base: "", pr.head: pr.sha}, default_branch=pr.base
            )
            found = merge.plan(
                self.reader,
                self.repo,
                pr,
                refs,
                self.configured,
                self.ci_required,
            )
            waiting = merge.CHECKS.get(pr.checks, "").format(sha=pr.sha[:12])
            others = [p for p in found.problems if p != waiting]

            if pr.checks is None:
                unreported += 1

            if others or pr.checks == "failure":
                raise ReleaseError(
                    f"the release pull request #{number} cannot be merged: {'; '.join(found.problems)}"
                )

            for note in found.notes:
                logger.info("%s: %s", note, f"#{number}")

            if found.ok or (pr.checks is None and unreported >= SETTLE):
                logger.info(
                    "merging the release pull request #%s with %s",
                    number,
                    found.method,
                )

                return self.merges.merge_pull_request(
                    self.repo, number, found.method, pr.sha
                ).sha

            logger.info("waiting for CI on the release pull request #%s", number)

            if time.monotonic() >= deadline:
                raise ReleaseError(
                    f"CI on the release pull request #{number} did not pass within {int(self.wait)}s"
                )

            self.sleep(self.every)
