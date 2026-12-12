"""Promotions into the stable branch that a stable release would leave behind its tag, and the commits the stable branch has past a stable tag."""

from __future__ import annotations

from collections.abc import Sequence

from action_platform.abc.source_host import ListsOpenPullRequests
from action_platform.core.context import PullRequestRow
from action_platform.core.exception import ActionPlatformError, ReleaseError
from action_platform.core.flow import gitflow
from action_platform.core.flow.gitflow import Missing
from action_platform.runtime.logging import logger

SHOWN = 5


def promoting(head: str) -> bool:
    return head == "develop" or gitflow.kind_of(head) in {"release", "hotfix"}


def pending(
    rows: Sequence[PullRequestRow], stable: str, own: str | None = None
) -> list[PullRequestRow]:
    """The open pull requests that would move `stable` once merged, the release's own branch `own` left out."""
    return [
        r
        for r in rows
        if r.state == "open"
        and r.base == stable
        and r.head != own
        and promoting(r.head)
    ]


def refusal(stable: str, rows: Sequence[PullRequestRow]) -> str:
    listed = "; ".join(f"#{r.number} {r.head}" for r in rows)

    return (
        f"{len(rows)} promotion pull request(s) into {stable} still open: {listed}. "
        f"Merged after the tag, they move {stable} past it. "
        "Merge them first (pull_requests_merge, `action-platform merge <number>`) or close them, then release"
    )


def guard(host: object, repo: str | None, stable: str, own: str | None) -> None:
    """Refuse a release on `stable` while another promotion into it is open; a host that does not list pull requests, or fails to, is not checked."""
    if not repo or not isinstance(host, ListsOpenPullRequests):
        return

    try:
        rows = host.open_pull_requests(repo, stable)
    except (ActionPlatformError, OSError) as e:
        logger.warning("open promotions into %s not checked: %s", stable, e)
        return

    found = pending(rows, stable, own)

    if found:
        raise ReleaseError(refusal(stable, found))


def ahead(tag: str, stable: str, missing: Sequence[Missing]) -> str:
    listed = "; ".join(f"{m.sha[:7]} {m.subject}" for m in missing[:SHOWN])

    return f"{stable} has {len(missing)} commit(s) past {tag}: {listed}"


def ahead_fix(stable: str) -> str:
    return f"Cut a new patch release from {stable} and deploy it instead of this tag"
