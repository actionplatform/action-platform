"""What each remote branch stands for, answered from the code host without a clone, and which of them are safe to delete."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal

from action_platform.abc.source_host import ReadsRepository
from action_platform.core.context import PullRequestRow
from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow import gitflow as rules
from action_platform.core.flow.hosted.remote import RemoteRefs

BUMP = re.compile(r"^chore\((platform|release)\)!?:")
PrState = Literal["open", "merged", "closed", "none"]
ORDER: tuple[PrState, ...] = ("open", "merged", "closed")


@dataclass
class BranchState:
    name: str
    sha: str
    date: datetime | None
    ahead: int
    pr_state: PrState
    pr_number: int | None
    tip_is_pr_head: bool | None
    protected: bool
    default: bool
    bump_only: bool = False


@dataclass
class PruneItem:
    branch: str
    sha: str
    pr_number: int | None
    kind: Literal["closed", "merged"]
    reason: str


def _chosen(
    name: str, sha: str, prs: list[PullRequestRow]
) -> tuple[PrState, PullRequestRow | None]:
    own = [p for p in prs if p.head == name]

    for state in ORDER:
        found = [p for p in own if p.state == state]
        same = [p for p in found if p.head_sha == sha]

        if found:
            return state, (same or found)[0]

    return "none", None


def _only_bumps(reader: ReadsRepository, repo: str, head: str, name: str) -> bool:
    ahead = reader.compare(repo, head, name)

    return bool(ahead) and all(BUMP.match(c.subject) for c in ahead)


def states(
    reader: ReadsRepository,
    repo: str,
    refs: RemoteRefs,
    prs: list[PullRequestRow],
) -> list[BranchState]:
    """One row per remote branch: its last commit date, the state of its pull request, whether its tip is that request's head, and the commits it has over the default branch."""
    base = refs.default_branch

    if base is None:
        raise ActionPlatformError(
            f"{repo} reports no default branch, so no branch can be told apart from it"
        )

    kept = rules.current().protected
    out: list[BranchState] = []

    for name, sha in sorted(refs.branches.items()):
        is_default = name == base
        ahead = [] if is_default else reader.compare(repo, base, name)
        newest = ahead[0] if ahead else None

        if newest is None:
            latest = reader.commits(repo, name, limit=1)
            newest = latest[0] if latest else None

        state, pr = _chosen(name, sha, prs)
        tip_is_head = None if pr is None else pr.head_sha == sha
        bump_only = (
            state == "merged"
            and pr is not None
            and pr.head_sha is not None
            and not tip_is_head
            and _only_bumps(reader, repo, pr.head_sha, name)
        )
        out.append(
            BranchState(
                name=name,
                sha=sha,
                date=newest.date if newest else None,
                ahead=len(ahead),
                pr_state=state,
                pr_number=pr.number if pr else None,
                tip_is_pr_head=tip_is_head,
                protected=name in kept,
                default=is_default,
                bump_only=bump_only,
            )
        )

    return out


def _aged(row: BranchState, older_than: timedelta | None, now: datetime) -> bool:
    if older_than is None:
        return True

    return row.date is not None and now - row.date >= older_than


def plan(
    rows: list[BranchState],
    include_closed: bool = False,
    older_than: timedelta | None = None,
    now: datetime | None = None,
    blocked: frozenset[str] = frozenset(),
) -> list[PruneItem]:
    """The branches that may go: a merged pull request whose head is the tip, or whose tip only adds platform bump commits; with `include_closed`, a closed unmerged one whose head is the tip and that is older than `older_than`. Closed come first. A default, protected, blocked or open-pull-request branch never does."""
    moment = now or datetime.now(timezone.utc)
    closed: list[PruneItem] = []
    merged: list[PruneItem] = []

    for row in rows:
        if row.default or row.protected or row.name in blocked:
            continue

        if row.pr_state == "merged" and row.tip_is_pr_head:
            merged.append(
                PruneItem(
                    row.name,
                    row.sha,
                    row.pr_number,
                    "merged",
                    f"#{row.pr_number} merged and the tip is its head",
                )
            )
        elif row.pr_state == "merged" and row.bump_only:
            merged.append(
                PruneItem(
                    row.name,
                    row.sha,
                    row.pr_number,
                    "merged",
                    f"#{row.pr_number} merged and the tip only adds platform bump commits",
                )
            )
        elif (
            include_closed
            and row.pr_state == "closed"
            and row.tip_is_pr_head
            and _aged(row, older_than, moment)
        ):
            closed.append(
                PruneItem(
                    row.name,
                    row.sha,
                    row.pr_number,
                    "closed",
                    f"#{row.pr_number} closed without merging and the tip is its head",
                )
            )

    return closed + merged
