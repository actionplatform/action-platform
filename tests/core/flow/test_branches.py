from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from action_platform.core.context import CommitRow, PullRequestRow
from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow.hosted.branches import plan, states
from action_platform.core.flow.hosted.remote import RemoteRefs

NOW = datetime(2026, 12, 15, tzinfo=timezone.utc)


def commit(subject: str, days: int = 1) -> CommitRow:
    return CommitRow(
        sha=subject[:7],
        subject=subject,
        author=None,
        date=NOW - timedelta(days=days),
    )


def pr(number: int, head: str, state: str, sha: str, base: str = "develop"):
    return PullRequestRow(
        number=number,
        title="t",
        url=None,
        author=None,
        head=head,
        base=base,
        state=state,
        draft=False,
        created_at=None,
        updated_at=None,
        merged_at=None,
        source="fake",
        head_sha=sha,
    )


class Reader:
    def __init__(self, ahead=None, newer=None, old_days=1):
        self.ahead = ahead or {}
        self.newer = newer or {}
        self.old_days = old_days

    def compare(self, repo, base, head):
        if base == "main":
            return self.ahead.get(head, [commit("feat: x", self.old_days)])

        return self.newer.get((base, head), [])

    def commits(self, repo, ref, limit=50, path=None):
        return [commit("feat: y", self.old_days)]


REFS = RemoteRefs(
    branches={
        "main": "m1",
        "develop": "d1",
        "feature/1-done": "t1",
        "feature/2-open": "t2",
        "feature/3-ahead": "t3",
        "chore/4-bump": "t4",
        "feature/5-closed": "t5",
        "feature/6-nopr": "t6",
    },
    default_branch="main",
)
PRS = [
    pr(1, "feature/1-done", "merged", "t1"),
    pr(2, "feature/2-open", "open", "t2"),
    pr(3, "feature/3-ahead", "merged", "h3"),
    pr(4, "chore/4-bump", "merged", "h4"),
    pr(5, "feature/5-closed", "closed", "t5"),
    pr(9, "develop", "merged", "d1", base="main"),
    pr(10, "main", "merged", "m1", base="develop"),
]
NEWER = {
    ("h3", "feature/3-ahead"): [commit("feat: more work")],
    ("h4", "chore/4-bump"): [commit("chore(platform): update the platform settings")],
}


def names(items):
    return [i.branch for i in items]


class StatesTest(unittest.TestCase):
    def rows(self, **kw):
        return {r.name: r for r in states(Reader(newer=NEWER, **kw), "a/b", REFS, PRS)}

    def test_each_branch_reports_its_pull_request_and_whether_the_tip_is_its_head(self):
        rows = self.rows()

        self.assertEqual(rows["feature/1-done"].pr_state, "merged")
        self.assertTrue(rows["feature/1-done"].tip_is_pr_head)
        self.assertEqual(rows["feature/2-open"].pr_state, "open")
        self.assertFalse(rows["feature/3-ahead"].tip_is_pr_head)
        self.assertEqual(rows["feature/5-closed"].pr_state, "closed")
        self.assertEqual(rows["feature/6-nopr"].pr_state, "none")
        self.assertIsNone(rows["feature/6-nopr"].tip_is_pr_head)

    def test_the_commits_ahead_and_the_last_commit_date_come_from_the_host(self):
        rows = self.rows(old_days=40)

        self.assertEqual(rows["feature/1-done"].ahead, 1)
        self.assertEqual(rows["feature/1-done"].date, NOW - timedelta(days=40))
        self.assertEqual(rows["main"].ahead, 0)
        self.assertTrue(rows["main"].default)

    def test_a_remote_without_a_default_branch_is_refused(self):
        with self.assertRaises(ActionPlatformError):
            states(Reader(), "a/b", RemoteRefs(branches={"x": "1"}), [])


class PlanTest(unittest.TestCase):
    def plan(self, **kw):
        rows = states(Reader(newer=NEWER, old_days=kw.pop("days", 1)), "a/b", REFS, PRS)

        return plan(rows, now=NOW, **kw)

    def test_a_merged_branch_whose_tip_is_the_pull_request_head_goes_with_its_reason(
        self,
    ):
        found = {i.branch: i for i in self.plan()}

        self.assertIn("feature/1-done", found)
        self.assertIn("#1 merged", found["feature/1-done"].reason)

    def test_a_merged_branch_that_only_adds_platform_bump_commits_goes(self):
        self.assertIn("chore/4-bump", names(self.plan()))

    def test_an_open_pull_request_a_branch_ahead_of_its_head_and_a_branch_without_one_stay(
        self,
    ):
        kept = set(names(self.plan()))

        self.assertNotIn("feature/2-open", kept)
        self.assertNotIn("feature/3-ahead", kept)
        self.assertNotIn("feature/6-nopr", kept)

    def test_the_default_and_the_protected_branches_never_go_even_when_merged(self):
        kept = set(names(self.plan(include_closed=True)))

        self.assertFalse({"main", "develop"} & kept)

    def test_a_branch_a_host_rule_protects_stays(self):
        rows = states(Reader(newer=NEWER), "a/b", REFS, PRS)

        self.assertNotIn(
            "feature/1-done", names(plan(rows, blocked=frozenset({"feature/1-done"})))
        )

    def test_closed_branches_need_include_closed_and_are_listed_first(self):
        self.assertNotIn("feature/5-closed", names(self.plan()))

        found = self.plan(include_closed=True)

        self.assertEqual(found[0].branch, "feature/5-closed")
        self.assertEqual(found[0].kind, "closed")

    def test_older_than_limits_the_closed_ones(self):
        week = timedelta(days=7)

        self.assertNotIn(
            "feature/5-closed", names(self.plan(include_closed=True, older_than=week))
        )
        self.assertIn(
            "feature/5-closed",
            names(self.plan(include_closed=True, older_than=week, days=30)),
        )


if __name__ == "__main__":
    unittest.main()
