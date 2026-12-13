"""action_platform.providers.source — what a branch's rules ask of a release merge, and the release branch removed after."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.abc.source_host import (
    CreatesBranches,
    DeletesMergedHeads,
    LandsPullRequests,
)
from action_platform.core.exception import ProviderError
from action_platform.providers.source import rest
from action_platform.providers.source.bitbucket import SourceBitbucket
from action_platform.providers.source.github import SourceGithub
from action_platform.providers.source.gitlab import SourceGitlab

PULL = {
    "number": 7,
    "state": "open",
    "merged": False,
    "draft": False,
    "mergeable_state": "blocked",
    "head": {"sha": "h1"},
    "base": {"ref": "main"},
}
RULES = [
    {
        "type": "required_status_checks",
        "parameters": {"required_status_checks": [{"context": "test"}]},
    },
    {"type": "pull_request", "parameters": {"required_approving_review_count": 0}},
]


class GithubLandingTest(unittest.TestCase):
    def setUp(self):
        self.host = SourceGithub(repo="acme/x", token="ghp")
        self.calls: list[tuple] = []
        self.answers: dict[str, object] = {
            "/rules/branches/main": RULES,
            "/branches/main/protection": rest.Missing("404"),
            "/pulls/7": PULL,
            "/commits/h1/check-runs?per_page=100": {
                "check_runs": [{"name": "test", "status": "in_progress"}]
            },
            "/commits/h1/status": {"statuses": []},
            "": {"allow_merge_commit": False, "allow_squash_merge": True},
            "/pulls/7/merge": {"sha": "m1"},
        }

    def call(self, method, url, headers, body=None, ok=(200, 201, 204)):
        path = url.split("/repos/acme/x")[1]
        self.calls.append((method, path, body))
        found = self.answers.get(path, {})

        if isinstance(found, Exception):
            raise found

        return found

    def test_it_lands_pull_requests(self):
        self.assertIsInstance(self.host, LandsPullRequests)
        self.assertNotIsInstance(
            SourceBitbucket(repo="acme/x", token="t"), LandsPullRequests
        )

    def test_reviews_and_code_owners_are_what_it_cannot_give(self):
        self.answers["/rules/branches/main"] = [
            {
                "type": "pull_request",
                "parameters": {
                    "required_approving_review_count": 2,
                    "require_code_owner_review": True,
                },
            }
        ]

        with mock.patch.object(rest, "call", self.call):
            missing = self.host.merge_rules("main")

        self.assertEqual(missing, ["2 approving review(s)", "a code owner review"])

    def test_checks_alone_ask_nothing_it_cannot_give(self):
        with mock.patch.object(rest, "call", self.call):
            self.assertEqual(self.host.merge_rules("main"), [])

    def test_classic_protection_reviews_count_too(self):
        self.answers["/rules/branches/main"] = []
        self.answers["/branches/main/protection"] = {
            "required_pull_request_reviews": {"required_approving_review_count": 1}
        }

        with mock.patch.object(rest, "call", self.call):
            self.assertEqual(self.host.merge_rules("main"), ["1 approving review(s)"])

    def test_a_branch_already_gone_is_not_an_error(self):
        self.answers["/git/refs/heads/release/1.0.0"] = rest.Missing("404")

        with mock.patch.object(rest, "call", self.call):
            self.host.delete_branch("release/1.0.0")

        self.assertEqual(
            self.calls[-1][:2], ("DELETE", "/git/refs/heads/release/1.0.0")
        )


class GithubBranchTest(GithubLandingTest):
    def test_a_branch_starts_at_a_commit(self):
        self.assertIsInstance(self.host, CreatesBranches)

        with mock.patch.object(rest, "call", self.call):
            self.assertTrue(self.host.create_branch("chore/sync-main-1.0.0", "m1"))

        self.assertEqual(
            self.calls[-1],
            (
                "POST",
                "/git/refs",
                {"ref": "refs/heads/chore/sync-main-1.0.0", "sha": "m1"},
            ),
        )

    def test_a_branch_already_there_is_left_as_it_is(self):
        self.answers["/git/refs"] = ProviderError("→ 422: Reference already exists")

        with mock.patch.object(rest, "call", self.call):
            self.assertFalse(self.host.create_branch("chore/sync-main-1.0.0", "m1"))


class GithubMergedHeadsTest(GithubLandingTest):
    def test_it_deletes_merged_heads_and_can_stop(self):
        self.answers[""] = {"delete_branch_on_merge": True}

        with mock.patch.object(rest, "call", self.call):
            self.assertIsInstance(self.host, DeletesMergedHeads)
            self.assertTrue(self.host.deletes_merged_heads())
            self.host.keep_merged_heads()

        self.assertIn(("PATCH", "", {"delete_branch_on_merge": False}), self.calls)

    def test_a_ruleset_deletion_rule_blocks_deletion(self):
        self.answers["/rules/branches/main"] = [{"type": "deletion"}]

        with mock.patch.object(rest, "call", self.call):
            self.assertTrue(self.host.blocks_deletion("main"))

    def test_an_unprotected_branch_can_be_deleted(self):
        self.answers["/rules/branches/develop"] = []
        self.answers["/branches/develop/protection"] = rest.Missing("404")

        with mock.patch.object(rest, "call", self.call):
            self.assertFalse(self.host.blocks_deletion("develop"))

    def test_classic_protection_blocks_deletion_unless_it_allows_it(self):
        self.answers["/rules/branches/main"] = []
        self.answers["/branches/main/protection"] = {
            "allow_deletions": {"enabled": False}
        }

        with mock.patch.object(rest, "call", self.call):
            self.assertTrue(self.host.blocks_deletion("main"))
            self.answers["/branches/main/protection"] = {
                "allow_deletions": {"enabled": True}
            }
            self.assertFalse(self.host.blocks_deletion("main"))


class GitlabLandingTest(unittest.TestCase):
    def setUp(self):
        self.host = SourceGitlab(repo="acme/x", token="glpat")
        self.calls: list[tuple] = []
        self.answers: dict[str, object] = {}

    def call(self, method, url, headers, body=None, ok=(200, 201, 204)):
        path = url.split("/projects/acme%2Fx")[1]
        self.calls.append((method, path, body))

        return self.answers.get(path, {})

    def test_required_approvals_are_what_it_cannot_give(self):
        self.answers["/approval_rules"] = [
            {"approvals_required": 1, "protected_branches": []},
            {"approvals_required": 3, "protected_branches": [{"name": "develop"}]},
        ]

        with mock.patch.object(rest, "call", self.call):
            self.assertEqual(self.host.merge_rules("main"), ["1 approval(s)"])


class GithubCliLoginTest(unittest.TestCase):
    def login(self, code=0, out="gho_cli\n", web=None):
        done = mock.Mock(returncode=code, stdout=out)

        return (
            mock.patch("shutil.which", return_value="gh"),
            mock.patch("subprocess.run", return_value=done),
        )

    def test_without_a_token_the_gh_login_signs_the_rest_calls(self):
        host = SourceGithub(repo="acme/x")
        seen = []
        which, run = self.login()

        with (
            which,
            run as ran,
            mock.patch.object(
                rest, "call", lambda m, u, headers, b=None, *a: seen.append(headers)
            ),
        ):
            host.delete_branch("release/1.0.0")
            host.delete_branch("release/1.0.1")

        self.assertEqual(seen[0]["authorization"], "Bearer gho_cli")
        self.assertEqual(ran.call_count, 1)
        self.assertEqual(
            ran.call_args.args[0], ["gh", "auth", "token", "--hostname", "github.com"]
        )

    def test_a_configured_token_wins(self):
        which, run = self.login()

        with which, run as ran:
            self.assertEqual(SourceGithub(repo="acme/x", token="ghp")._bearer(), "ghp")

        ran.assert_not_called()

    def test_no_login_is_a_clear_error(self):
        which, run = self.login(code=1, out="")

        with which, run, self.assertRaisesRegex(Exception, "gh auth login"):
            SourceGithub(repo="acme/x").merge_rules("main")

    def test_enterprise_asks_gh_for_its_own_host(self):
        which, run = self.login()

        with which, run as ran:
            SourceGithub(repo="acme/x", base_url="https://ghe.acme.io/api/v3")._bearer()

        self.assertEqual(ran.call_args.args[0][-1], "ghe.acme.io")


class GitlabBranchTest(unittest.TestCase):
    def test_a_branch_starts_at_a_commit(self):
        host = SourceGitlab(repo="acme/x", token="glpat")
        calls = []

        def call(method, url, headers, body=None, ok=(200, 201, 204)):
            calls.append((method, url.split("/projects/acme%2Fx")[1], body))

            if len(calls) > 1:
                raise ProviderError("→ 400: Branch already exists")

            return {}

        with mock.patch.object(rest, "call", call):
            self.assertTrue(host.create_branch("chore/sync-main-1.0.0", "m1"))
            self.assertFalse(host.create_branch("chore/sync-main-1.0.0", "m1"))

        self.assertEqual(
            calls[0],
            (
                "POST",
                "/repository/branches",
                {"branch": "chore/sync-main-1.0.0", "ref": "m1"},
            ),
        )
