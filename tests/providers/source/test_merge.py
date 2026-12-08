"""action_platform.providers.source — a pull request's CI and reviews read from the host, and the merge sent to it."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.abc.source_host import MergesPullRequests
from action_platform.core.exception import ProviderError
from action_platform.providers.source import rest
from action_platform.providers.source.bitbucket import SourceBitbucket
from action_platform.providers.source.github import SourceGithub
from action_platform.providers.source.gitlab import SourceGitlab


def github_pr(rollup="SUCCESS", decision="APPROVED", **changes):
    return {
        "data": {
            "repository": {
                "pullRequest": {
                    "number": 7,
                    "url": "https://github.com/acme/x/pull/7",
                    "state": "OPEN",
                    "isDraft": False,
                    "headRefName": "feature/7-x",
                    "baseRefName": "develop",
                    "headRefOid": "abc",
                    "reviewDecision": decision,
                    "commits": {
                        "nodes": [
                            {
                                "commit": {
                                    "statusCheckRollup": {"state": rollup}
                                    if rollup
                                    else None
                                }
                            }
                        ]
                    },
                    **changes,
                }
            }
        }
    }


class Calls:
    def __init__(self, answers):
        self.answers = answers
        self.seen: list[tuple] = []

    def __call__(self, method, url, headers, body=None, ok=(200, 201, 204)):
        self.seen.append((method, url, body))

        for suffix, answer in self.answers.items():
            if url.endswith(suffix):
                if isinstance(answer, Exception):
                    raise answer

                return answer

        raise AssertionError(url)


class GithubMergeTest(unittest.TestCase):
    def setUp(self):
        self.host = SourceGithub(repo="acme/x", token="ghp")

    def test_the_pull_request_is_one_graphql_query(self):
        calls = Calls({"/graphql": github_pr()})

        with mock.patch.object(rest, "call", calls):
            found = self.host.pull_request("acme/x", 7)

        self.assertEqual(
            (found.head, found.base, found.sha, found.state, found.draft),
            ("feature/7-x", "develop", "abc", "open", False),
        )
        self.assertEqual((found.checks, found.reviews), ("success", "approved"))
        self.assertEqual(calls.seen[0][2]["variables"]["number"], 7)

    def test_rollup_and_decision_map_to_the_platform_words(self):
        cases = [
            (("PENDING", "REVIEW_REQUIRED"), ("pending", "required")),
            (("EXPECTED", "CHANGES_REQUESTED"), ("pending", "changes_requested")),
            (("ERROR", None), ("failure", None)),
            ((None, None), (None, None)),
        ]

        for (rollup, decision), expected in cases:
            with (
                self.subTest(rollup),
                mock.patch.object(
                    rest, "call", Calls({"/graphql": github_pr(rollup, decision)})
                ),
            ):
                found = self.host.pull_request("acme/x", 7)

                self.assertEqual((found.checks, found.reviews), expected)

    def test_the_query_reads_the_checks_and_the_merge_state(self):
        calls = Calls({"/graphql": github_pr()})

        with mock.patch.object(rest, "call", calls):
            self.host.pull_request("acme/x", 7)

        query = calls.seen[0][2]["query"]
        for field in ("mergeable", "mergeStateStatus", "contexts", "startedAt"):
            self.assertIn(field, query)

    def test_unfinished_and_failed_checks_are_named_and_green_ones_are_not(self):
        nodes = [
            {
                "__typename": "CheckRun",
                "name": "build",
                "status": "QUEUED",
                "conclusion": None,
                "startedAt": "2026-12-08T11:50:00Z",
            },
            {
                "__typename": "CheckRun",
                "name": "test",
                "status": "COMPLETED",
                "conclusion": "FAILURE",
                "startedAt": None,
            },
            {
                "__typename": "CheckRun",
                "name": "lint",
                "status": "COMPLETED",
                "conclusion": "SUCCESS",
                "startedAt": None,
            },
            {
                "__typename": "StatusContext",
                "context": "ci/jenkins",
                "state": "PENDING",
                "createdAt": "2026-12-08T11:55:00Z",
            },
        ]
        answer = github_pr("PENDING")
        pull = answer["data"]["repository"]["pullRequest"]
        pull["commits"]["nodes"][0]["commit"]["statusCheckRollup"]["contexts"] = {
            "nodes": nodes
        }
        pull.update(mergeable="CONFLICTING", mergeStateStatus="BLOCKED")

        with mock.patch.object(rest, "call", Calls({"/graphql": answer})):
            found = self.host.pull_request("acme/x", 7)

        self.assertEqual(
            [(c.name, c.status) for c in found.check_states],
            [("build", "queued"), ("test", "failure"), ("ci/jenkins", "running")],
        )
        self.assertEqual(found.check_states[0].since.minute, 50)
        self.assertTrue(found.conflicts)
        self.assertTrue(found.blocked)

    def test_a_host_that_lists_no_checks_leaves_the_detail_empty(self):
        with mock.patch.object(rest, "call", Calls({"/graphql": github_pr()})):
            found = self.host.pull_request("acme/x", 7)

        self.assertEqual(found.check_states, ())
        self.assertFalse(found.conflicts)
        self.assertFalse(found.blocked)

    def test_a_missing_pull_request_is_a_provider_error(self):
        with (
            mock.patch.object(
                rest,
                "call",
                Calls({"/graphql": {"data": {"repository": {"pullRequest": None}}}}),
            ),
            self.assertRaisesRegex(ProviderError, "#7"),
        ):
            self.host.pull_request("acme/x", 7)

    def test_the_merge_names_the_method_and_pins_the_head(self):
        calls = Calls({"/pulls/7/merge": {"merged": True, "sha": "m1"}})

        with mock.patch.object(rest, "call", calls):
            ref = self.host.merge_pull_request("acme/x", 7, "rebase", "abc")

        self.assertEqual(ref.sha, "m1")
        self.assertEqual(
            calls.seen[0][0::2], ("PUT", {"merge_method": "rebase", "sha": "abc"})
        )

    def test_a_merge_github_did_not_make_is_an_error(self):
        with (
            mock.patch.object(
                rest, "call", Calls({"/merge": {"merged": False, "message": "nope"}})
            ),
            self.assertRaisesRegex(ProviderError, "nope"),
        ):
            self.host.merge_pull_request("acme/x", 7, "merge", "abc")


class GitlabMergeTest(unittest.TestCase):
    def setUp(self):
        self.host = SourceGitlab(repo="acme/x", token="glpat")

    def mr(self, pipeline="success", approvals=None):
        return Calls(
            {
                "/merge_requests/7": {
                    "iid": 7,
                    "web_url": "https://gitlab.com/acme/x/-/merge_requests/7",
                    "source_branch": "feature/7-x",
                    "target_branch": "develop",
                    "sha": "abc",
                    "state": "opened",
                    "draft": False,
                    "head_pipeline": {"status": pipeline} if pipeline else None,
                },
                "/approvals": approvals
                if approvals is not None
                else {"approvals_required": 1, "approvals_left": 0},
            }
        )

    def test_the_merge_request_with_its_pipeline_and_approvals(self):
        with mock.patch.object(rest, "call", self.mr()):
            found = self.host.pull_request("acme/x", 7)

        self.assertEqual(
            (found.state, found.sha, found.checks, found.reviews),
            ("open", "abc", "success", "approved"),
        )

    def test_pipeline_and_approvals_map_to_the_platform_words(self):
        cases = [
            ("failed", {"approvals_left": 1}, ("failure", "required")),
            ("running", {"approvals_required": 0}, ("pending", None)),
            (None, rest.Missing("404"), (None, None)),
        ]

        for pipeline, approvals, expected in cases:
            with (
                self.subTest(pipeline),
                mock.patch.object(rest, "call", self.mr(pipeline, approvals)),
            ):
                found = self.host.pull_request("acme/x", 7)

                self.assertEqual((found.checks, found.reviews), expected)

    def test_squash_is_a_flag_of_the_merge(self):
        calls = Calls({"/merge": {"state": "merged", "squash_commit_sha": "s1"}})

        with mock.patch.object(rest, "call", calls):
            ref = self.host.merge_pull_request("acme/x", 7, "squash", "abc")

        self.assertEqual(ref.sha, "s1")
        self.assertEqual(calls.seen[0][0::2], ("PUT", {"sha": "abc", "squash": True}))

    def test_rebase_is_refused_before_anything_is_sent(self):
        calls = Calls({})

        with (
            mock.patch.object(rest, "call", calls),
            self.assertRaisesRegex(
                ProviderError, r"merge or squash in \[gitflow\.merge\]"
            ),
        ):
            self.host.merge_pull_request("acme/x", 7, "rebase", "abc")

        self.assertEqual(calls.seen, [])


class CapabilityTest(unittest.TestCase):
    def test_github_and_gitlab_merge_bitbucket_does_not(self):
        self.assertIsInstance(SourceGithub(repo="a/b"), MergesPullRequests)
        self.assertIsInstance(SourceGitlab(repo="a/b"), MergesPullRequests)
        self.assertNotIsInstance(
            SourceBitbucket(repo="a/b", token="t", username="u"), MergesPullRequests
        )
