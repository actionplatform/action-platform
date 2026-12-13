"""action_platform.core.flow.hosted.merge — the gates a pull request passes before a merge and the method git-flow merges it with."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from action_platform.core.config import Config
from action_platform.core.context import CheckState, CommitRow, PullRequestState
from action_platform.core.exception import ConfigError
from action_platform.core.flow import gitflow
from action_platform.core.flow.hosted.merge import plan
from action_platform.core.flow.hosted.remote import RemoteRefs

REFS = RemoteRefs(
    branches={"develop": "d", "main": "m", "feature/7-x": "f"}, default_branch="main"
)


def c(subject: str) -> CommitRow:
    return CommitRow(sha=subject[:3], subject=subject, author=None, date=None)


class Reader:
    def __init__(self, commits=None):
        self.commits_ = commits if commits is not None else [c("feat: x")]
        self.asked = []

    def compare(self, repo, base, head):
        self.asked.append((base, head))

        return self.commits_


class DeletingReader(Reader):
    def __init__(self, deletes=True, blocked=()):
        super().__init__()
        self.deletes = deletes
        self.blocked = set(blocked)

    def deletes_merged_heads(self):
        return self.deletes

    def keep_merged_heads(self):
        self.deletes = False

    def blocks_deletion(self, branch):
        return branch in self.blocked


def pr(**changes) -> PullRequestState:
    values = {
        "number": 7,
        "url": "https://x/pr/7",
        "head": "feature/7-x",
        "base": "develop",
        "sha": "0123456789abcdef",
        "state": "open",
        "draft": False,
        "checks": "success",
        "reviews": "approved",
    }

    return PullRequestState(**{**values, **changes})


NOW = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)


def ago(**delta) -> datetime:
    return NOW - timedelta(**delta)


class MergePlanTest(unittest.TestCase):
    def test_a_queued_check_is_named_with_how_long_it_has_waited(self):
        found = plan(
            Reader(),
            "acme/x",
            pr(
                checks="pending",
                check_states=(
                    CheckState("build", "queued", ago(minutes=10)),
                    CheckState("lint", "running", ago(seconds=30)),
                ),
            ),
            REFS,
            now=NOW,
        )

        self.assertEqual(
            found.problems,
            [
                "CI is still running on 0123456789ab: "
                "build queued for 10 min, lint running for 30 s"
            ],
        )

    def test_a_queued_check_without_a_start_time_gets_no_duration(self):
        found = plan(
            Reader(),
            "acme/x",
            pr(checks="pending", check_states=(CheckState("build", "queued"),)),
            REFS,
            now=NOW,
        )

        self.assertEqual(
            found.problems, ["CI is still running on 0123456789ab: build queued"]
        )

    def test_a_failed_check_is_named_and_a_pending_one_is_not(self):
        found = plan(
            Reader(),
            "acme/x",
            pr(
                checks="failure",
                check_states=(
                    CheckState("test", "failure"),
                    CheckState("deploy", "queued", ago(minutes=3)),
                ),
            ),
            REFS,
            now=NOW,
        )

        self.assertEqual(found.problems, ["CI failed on 0123456789ab: test failed"])

    def test_a_conflict_is_a_problem(self):
        found = plan(Reader(), "acme/x", pr(conflicts=True), REFS)

        self.assertEqual(found.problems, ["#7 has merge conflicts with develop"])

    def test_a_host_block_nothing_explains_says_so_without_a_cause(self):
        found = plan(Reader(), "acme/x", pr(blocked=True), REFS)

        self.assertEqual(
            found.problems,
            [
                "the code host blocks the merge of #7 and reports no cause: "
                "open it on the host to see the rule"
            ],
        )

    def test_a_host_block_a_gate_explains_adds_nothing(self):
        found = plan(Reader(), "acme/x", pr(blocked=True, draft=True), REFS)

        self.assertEqual(found.problems, ["#7 is a draft"])

    def test_a_green_reviewed_git_flow_pull_request_merges_by_squash(self):
        reader = Reader()
        found = plan(reader, "acme/x", pr(), REFS)

        self.assertTrue(found.ok)
        self.assertEqual((found.method, found.checked_commits), ("squash", 1))
        self.assertEqual(reader.asked, [("develop", "0123456789abcdef")])

    def test_no_review_required_is_not_a_problem(self):
        self.assertTrue(plan(Reader(), "acme/x", pr(reviews=None), REFS).ok)

    def test_each_gate_names_its_problem(self):
        cases = {
            "is a draft": {"draft": True},
            "is merged": {"state": "merged"},
            "CI is still running on 0123456789ab": {"checks": "pending"},
            "CI failed": {"checks": "failure"},
            "no CI check reported": {"checks": None},
            "reviews the base branch requires are missing": {"reviews": "required"},
            "requested changes": {"reviews": "changes_requested"},
            "may not merge into 'main'": {"base": "main"},
            "not git-flow": {"head": "wip"},
        }

        for problem, changes in cases.items():
            with self.subTest(problem):
                found = plan(Reader(), "acme/x", pr(**changes), REFS)

                self.assertFalse(found.ok)
                self.assertTrue(
                    any(problem in p for p in found.problems), found.problems
                )

    def test_an_app_without_ci_needs_no_reported_check(self):
        found = plan(Reader(), "acme/x", pr(checks=None), REFS, ci_required=False)

        self.assertTrue(found.ok, found.problems)
        self.assertEqual(
            found.notes,
            ["CI is not configured for this app, so no checks were required"],
        )

    def test_a_check_reported_anyway_still_blocks_an_app_without_ci(self):
        for checks, problem in (
            ("failure", "CI failed"),
            ("pending", "CI is still running"),
        ):
            found = plan(Reader(), "acme/x", pr(checks=checks), REFS, ci_required=False)

            self.assertFalse(found.ok)
            self.assertTrue(any(problem in p for p in found.problems), found.problems)
            self.assertEqual(found.notes, [])

    def test_an_app_with_ci_still_needs_a_reported_check(self):
        found = plan(Reader(), "acme/x", pr(checks=None), REFS, ci_required=True)

        self.assertFalse(found.ok)
        self.assertEqual(found.notes, [])

    def test_a_commit_that_is_not_conventional_blocks_the_merge(self):
        found = plan(Reader([c("feat: a"), c("wip")]), "acme/x", pr(), REFS)

        self.assertEqual(found.problems, ["not a conventional commit: 'wip'"])

    def test_a_promotion_merges_with_a_merge_commit(self):
        for head, base in (("release/1.2.0", "main"), ("develop", "main")):
            with self.subTest(head):
                found = plan(Reader(), "acme/x", pr(head=head, base=base), REFS)

                self.assertEqual(found.method, "merge")
                self.assertTrue(found.ok, found.problems)

    def test_an_unprotected_long_lived_head_the_host_would_delete_is_kept(self):
        found = plan(DeletingReader(), "acme/x", pr(head="develop", base="main"), REFS)

        self.assertTrue(found.keep_head)
        self.assertTrue(found.ok, found.problems)
        self.assertTrue(
            any("turns `delete_branch_on_merge` off" in n for n in found.notes)
        )

    def test_a_long_lived_head_is_left_to_the_host_when_it_is_safe(self):
        for reader, head in (
            (DeletingReader(blocked=("develop",)), "develop"),
            (DeletingReader(deletes=False), "develop"),
            (DeletingReader(), "feature/7-x"),
            (Reader(), "develop"),
        ):
            with self.subTest(head):
                base = "main" if head == "develop" else "develop"
                found = plan(reader, "acme/x", pr(head=head, base=base), REFS)

                self.assertFalse(found.keep_head)

    def test_a_sync_branch_is_checked_for_what_it_adds_to_the_stable_branch(self):
        reader = Reader()
        found = plan(
            reader,
            "acme/x",
            pr(head="chore/sync-main-1.2.3"),
            REFS,
            {"chore": "squash"},
        )

        self.assertTrue(found.ok, found.problems)
        self.assertEqual(found.method, "merge")
        self.assertEqual(reader.asked, [("main", "0123456789abcdef")])

    def test_a_sync_branch_into_the_stable_branch_is_refused(self):
        found = plan(
            Reader(), "acme/x", pr(head="chore/sync-main-1.2.3", base="main"), REFS
        )

        self.assertTrue(any("may not merge into 'main'" in p for p in found.problems))

    def test_the_configured_method_wins_per_kind(self):
        found = plan(Reader(), "acme/x", pr(), REFS, {"feature": "rebase"})

        self.assertEqual(found.method, "rebase")


class MergeMethodTest(unittest.TestCase):
    def test_defaults_merge_promotions_and_squash_the_rest(self):
        methods = gitflow.current().merge_methods()

        self.assertEqual(
            {
                k: methods[k]
                for k in ("release", "hotfix", "develop", "feature", "bugfix")
            },
            {
                "release": "merge",
                "hotfix": "merge",
                "develop": "merge",
                "feature": "squash",
                "bugfix": "squash",
            },
        )

    def test_gitflow_merge_table_is_read_and_checked(self):
        config = Config.from_dict({"gitflow": {"merge": {"feature": "rebase"}}})

        self.assertEqual(config.merge_methods, {"feature": "rebase"})
        self.assertEqual(Config.from_dict({}).merge_methods, {})

        for bad in ({"feature": "octopus"}, "rebase"):
            with self.subTest(bad), self.assertRaises(ConfigError):
                _ = Config.from_dict({"gitflow": {"merge": bad}}).merge_methods
