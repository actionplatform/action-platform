"""Whether a pull request may be merged, answered from its code host: open, not a draft, CI green on its head, the reviews it needs, git-flow on its branches and commits — and the method git-flow merges it with."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from action_platform.abc.source_host import DeletesMergedHeads, ReadsRepository
from action_platform.core.context import CheckState, PullRequestState
from action_platform.core.flow import gitflow as rules
from action_platform.core.flow.hosted.remote import RemoteRefs
from action_platform.core.flow.waiting import describe

CHECKS = {
    "pending": "CI is still running on {sha}",
    "failure": "CI failed on {sha}",
    None: "no CI check reported on {sha}",
}
CONFLICTS = "#{number} has merge conflicts with {base}"
BLOCKED = "the code host blocks the merge of #{number} and reports no cause: open it on the host to see the rule"
LONG_LIVED = "{head} is a long-lived branch: if the code host deletes head branches on merge, the platform restores {head} at {sha} right after the merge"
KEEP_HEAD = "the code host deletes head branches on merge and nothing protects {head} from deletion: the platform turns `delete_branch_on_merge` off before merging, so {head} stays"
NO_CI = "CI is not configured for this app, so no checks were required"
REVIEWS = {
    "required": "the reviews the base branch requires are missing",
    "changes_requested": "a reviewer requested changes",
}


@dataclass
class MergePlan:
    number: int
    url: str
    head: str
    base: str
    sha: str
    method: str
    checked_commits: int = 0
    keep_head: bool = False
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def plan(
    reader: ReadsRepository,
    repo: str,
    pr: PullRequestState,
    refs: RemoteRefs,
    configured: dict[str, str] | None = None,
    ci_required: bool = True,
    now: datetime | None = None,
) -> MergePlan:
    found = MergePlan(
        number=pr.number,
        url=pr.url,
        head=pr.head,
        base=pr.base,
        sha=pr.sha,
        method=rules.merge_method(pr.head, configured),
    )

    if pr.head in rules.current().protected:
        found.notes.append(LONG_LIVED.format(head=pr.head, sha=pr.sha[:12]))
        found.keep_head = exposed(reader, pr.head)

    if found.keep_head:
        found.notes.append(KEEP_HEAD.format(head=pr.head))

    if pr.state != "open":
        found.problems.append(f"#{pr.number} is {pr.state}")

    if pr.draft:
        found.problems.append(f"#{pr.number} is a draft")

    if pr.checks is None and not ci_required:
        found.notes.append(NO_CI)
    elif pr.checks != "success":
        found.problems.append(_checks(pr, now))

    if pr.reviews in REVIEWS:
        found.problems.append(REVIEWS[pr.reviews])

    if pr.conflicts:
        found.problems.append(CONFLICTS.format(number=pr.number, base=pr.base))

    found.problems += _gitflow(reader, repo, pr, refs, found)

    if pr.blocked and not found.problems:
        found.problems.append(BLOCKED.format(number=pr.number))

    return found


def exposed(host: object, head: str) -> bool:
    """Whether merging a pull request from `head` would let the code host delete it: the host deletes merged heads and no rule of its own blocks deleting `head`."""
    if not isinstance(host, DeletesMergedHeads):
        return False

    return host.deletes_merged_heads() and not host.blocks_deletion(head)


def _checks(pr: PullRequestState, now: datetime | None) -> str:
    line = CHECKS[pr.checks].format(sha=pr.sha[:12])
    held = [c for c in pr.check_states if _holds(c, pr.checks)]

    if not held:
        return line

    return f"{line}: " + ", ".join(
        describe(c.name, c.status, c.since, now) for c in held
    )


def _holds(check: CheckState, rollup: str | None) -> bool:
    if rollup == "failure":
        return check.status == "failure"

    return check.status in ("queued", "running")


def _gitflow(
    reader: ReadsRepository,
    repo: str,
    pr: PullRequestState,
    refs: RemoteRefs,
    found: MergePlan,
) -> list[str]:
    """The branch rules, then the Conventional Commit of every commit the base lacks; a sync branch is checked only for what it adds to the stable branch, whose commits passed on their way there."""
    problems = [
        p
        for p in (
            rules.check_branch(pr.head),
            rules.check_target(
                pr.head,
                pr.base,
                refs.default_branch or pr.base,
                "develop" in refs.branches,
            ),
        )
        if p
    ]
    since = (
        refs.default_branch
        if rules.is_sync(pr.head) and refs.default_branch
        else pr.base
    )
    commits = reader.compare(repo, since, pr.sha)
    found.checked_commits = len(commits)

    return problems + [
        p for p in (rules.check_commit(c.message or c.subject) for c in commits) if p
    ]
