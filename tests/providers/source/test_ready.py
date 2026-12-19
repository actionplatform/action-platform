"""action_platform.providers.source — a draft pull (merge) request marked ready for review."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.abc.source_host import ReadiesPullRequests
from action_platform.core.exception import ProviderError
from action_platform.providers.source import rest
from action_platform.providers.source.bitbucket import SourceBitbucket
from action_platform.providers.source.github import SourceGithub
from action_platform.providers.source.gitlab import SourceGitlab


class ReadyTest(unittest.TestCase):
    def call(self, found: dict):
        self.seen: list[tuple] = []

        def call(method, url, headers, body=None, ok=(200, 201, 204)):
            self.seen.append((method, url, body))

            return found if method == "GET" else {"data": {}}

        return mock.patch.object(rest, "call", call)

    def test_github_marks_a_draft_ready_through_graphql(self):
        with self.call({"draft": True, "node_id": "PR_1"}):
            SourceGithub(repo="a/b", token="t").mark_ready("a/b", 90)

        method, url, body = self.seen[-1]
        self.assertEqual((method, url), ("POST", "https://api.github.com/graphql"))
        self.assertIn("markPullRequestReadyForReview", body["query"])
        self.assertEqual(body["variables"], {"id": "PR_1"})

    def test_github_leaves_a_ready_pull_request_alone(self):
        with self.call({"draft": False, "node_id": "PR_1"}):
            SourceGithub(repo="a/b", token="t").mark_ready("a/b", 90)

        self.assertEqual([m for m, _, _ in self.seen], ["GET"])

    def test_gitlab_drops_the_draft_prefix_of_the_title(self):
        with self.call({"title": "Draft: fix(ci): make it pass (#12)"}):
            SourceGitlab(repo="g/r", token="t").mark_ready("g/r", 4)

        method, url, body = self.seen[-1]
        self.assertEqual(method, "PUT")
        self.assertTrue(url.endswith("/projects/g%2Fr/merge_requests/4"))
        self.assertEqual(body, {"title": "fix(ci): make it pass (#12)"})

    def test_bitbucket_has_no_drafts(self):
        self.assertIsInstance(SourceGithub(repo="a/b"), ReadiesPullRequests)
        self.assertIsInstance(SourceGitlab(repo="a/b"), ReadiesPullRequests)
        self.assertNotIsInstance(
            SourceBitbucket(repo="a/b", token="t"), ReadiesPullRequests
        )


class NoBranchRulesTest(unittest.TestCase):
    def answer(self, message):
        calls = []

        def rest(method, path, body=None):
            calls.append(path)

            if "/rules/branches/" in path:
                raise ProviderError(
                    f"GET https://api.github.com{path} → 403: {message}"
                )

            raise ProviderError(f"GET {path} → 404: Branch not protected")

        host = SourceGithub(repo="a/b", token="t")

        with mock.patch.object(host, "_rest", side_effect=rest):
            return host, host.merge_rules("master")

    def test_a_plan_without_branch_rules_means_no_rules(self):
        host, missing = self.answer(
            "Upgrade to GitHub Pro or make this repository public to enable this feature."
        )

        self.assertEqual(missing, [])
        self.assertEqual(host.unreadable_rules, {"master"})

    def test_any_other_forbidden_answer_still_raises(self):
        with self.assertRaises(ProviderError):
            self.answer("Resource protected by organization SAML enforcement.")
