"""action_platform.core.release.landing — a release pull request merged only once the host lets it."""

from __future__ import annotations

import unittest

from action_platform.core.context import CommitRow, MergeRef, PullRequestState
from action_platform.core.exception import ReleaseError
from action_platform.core.release.landing import Landing, protected, release_branch


def pr(state="open", checks="success", reviews=None, draft=False):
    return PullRequestState(
        number=3,
        url="https://host/pr/3",
        head="release/1.2.3",
        base="main",
        sha="h1",
        state=state,
        draft=draft,
        checks=checks,
        reviews=reviews,
    )


class Host:
    repo = "acme/x"

    def __init__(self, states, rules=None):
        self.states = list(states)
        self.rules = rules or []
        self.merged: list[tuple] = []

    def merge_rules(self, branch):
        return self.rules

    def delete_branch(self, branch):
        return None

    def commits(self, repo, ref, limit=50, path=None):
        return []

    def compare(self, repo, base, head):
        return []

    def file(self, repo, ref, path):
        return None

    def listing(self, repo, ref, path):
        return []

    def tags(self, repo):
        return []

    def pull_request(self, repo, number):
        return self.states.pop(0) if len(self.states) > 1 else self.states[0]

    def merge_pull_request(self, repo, number, method, sha):
        self.merged.append((repo, number, method, sha))

        return MergeRef(number=number, sha="merge-sha")


class LandingTest(unittest.TestCase):
    def landing(self, host, wait=60.0, configured=None, ci_required=True):
        self.slept: list[float] = []

        return Landing(
            host,
            configured,
            wait=wait,
            every=1.0,
            sleep=self.slept.append,
            ci_required=ci_required,
        )

    def test_it_waits_for_the_checks_then_merges_a_release_with_a_merge_commit(self):
        host = Host([pr(checks="pending"), pr(checks="pending"), pr()])

        self.assertEqual(self.landing(host).land(3), "merge-sha")
        self.assertEqual(host.merged, [("acme/x", 3, "merge", "h1")])
        self.assertEqual(self.slept, [1.0, 1.0])

    def test_the_method_git_flow_configures_for_releases_is_used(self):
        host = Host([pr()])

        self.landing(host, configured={"release": "squash"}).land(3)

        self.assertEqual(host.merged[0][2], "squash")

    def test_no_check_ever_reported_merges_after_it_settles(self):
        host = Host([pr(checks=None)])

        self.assertEqual(self.landing(host).land(3), "merge-sha")
        self.assertEqual(len(self.slept), 7)

    def test_an_app_without_ci_merges_at_once_with_no_check_reported(self):
        host = Host([pr(checks=None)])

        self.assertEqual(self.landing(host, ci_required=False).land(3), "merge-sha")
        self.assertEqual(self.slept, [])

    def test_an_app_without_ci_still_refuses_a_failed_check(self):
        host = Host([pr(checks="failure")])

        with self.assertRaisesRegex(ReleaseError, "cannot be merged: CI failed"):
            self.landing(host, ci_required=False).land(3)

        self.assertEqual(host.merged, [])

    def test_a_failed_check_is_refused(self):
        host = Host([pr(checks="failure")])

        with self.assertRaisesRegex(ReleaseError, "cannot be merged: CI failed"):
            self.landing(host).land(3)

        self.assertEqual(host.merged, [])

    def test_missing_reviews_are_refused(self):
        with self.assertRaisesRegex(ReleaseError, "reviews the base branch requires"):
            self.landing(Host([pr(reviews="required")])).land(3)

    def test_a_closed_pull_request_is_refused(self):
        with self.assertRaisesRegex(ReleaseError, "#3 is closed"):
            self.landing(Host([pr(state="closed")])).land(3)

    def test_a_draft_is_refused(self):
        with self.assertRaisesRegex(ReleaseError, "draft"):
            self.landing(Host([pr(draft=True)])).land(3)

    def test_a_git_flow_gate_of_the_shared_merge_is_refused(self):
        host = Host([pr(checks="pending")])
        host.compare = lambda repo, base, head: [
            CommitRow(sha="c1", subject="wip", author=None, date=None)
        ]

        with self.assertRaisesRegex(ReleaseError, "not a conventional commit"):
            self.landing(host).land(3)

        self.assertEqual(host.merged, [])

    def test_checks_that_never_finish_time_out(self):
        host = Host([pr(checks="pending")])

        with self.assertRaisesRegex(ReleaseError, "did not pass within 0s"):
            self.landing(host, wait=0.0).land(3)

        self.assertEqual(host.merged, [])

    def test_rules_the_platform_cannot_meet_are_refused(self):
        host = Host([pr()], rules=["2 approving review(s)"])

        with self.assertRaisesRegex(ReleaseError, "2 approving review.*never bypasses"):
            self.landing(host).check("main")

    def test_a_host_that_cannot_merge_is_refused(self):
        with self.assertRaisesRegex(ReleaseError, "cannot merge one through its API"):
            Landing(object())


class BranchTest(unittest.TestCase):
    def test_git_flow_protected_branches(self):
        self.assertTrue(protected("main"))
        self.assertTrue(protected("master"))
        self.assertTrue(protected("develop"))
        self.assertFalse(protected("feature/1"))

    def test_the_release_branch_names_the_component(self):
        self.assertEqual(release_branch("", "1.2.3"), "release/1.2.3")
        self.assertEqual(release_branch("web", "1.2.3"), "release/web-1.2.3")


class UnreadableRulesTest(unittest.TestCase):
    def test_a_base_whose_rules_cannot_be_read_gets_a_warning(self):
        host = Host([])
        host.unreadable_rules = {"master"}

        self.assertIn("cannot be read", Landing(host, None).unreadable("master"))

    def test_a_base_with_readable_rules_gets_none(self):
        self.assertIsNone(Landing(Host([]), None).unreadable("master"))
