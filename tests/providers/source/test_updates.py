"""action_platform.providers.source — the open pull request of a branch found on the host and its description replaced."""

from __future__ import annotations

import json
import subprocess
import unittest
from unittest import mock

from action_platform.abc.source_host import FindsMergedPullRequests, UpdatesPullRequests
from action_platform.providers.source import build_source_host, rest
from action_platform.providers.source.github import SourceGithub
from action_platform.providers.source.gitlab import SourceGitlab
from tests.providers.source.test_merge import Calls


class GithubUpdatesTest(unittest.TestCase):
    def setUp(self):
        self.host = SourceGithub(repo="acme/x", token="ghp")

    def test_finds_the_open_pull_request_of_the_branch_into_the_base(self):
        calls = Calls(
            {
                "&base=develop": [
                    {"number": 7, "html_url": "https://github.com/acme/x/pull/7"}
                ]
            }
        )

        with mock.patch.object(rest, "call", calls):
            found = self.host.open_pull_request_for("acme/x", "feature/7-x", "develop")

        self.assertEqual(
            (found.number, found.url, found.existing),
            (7, "https://github.com/acme/x/pull/7", True),
        )
        self.assertIn("head=acme%3Afeature%2F7-x", calls.seen[0][1])

    def test_none_when_the_branch_has_no_open_pull_request(self):
        with mock.patch.object(rest, "call", Calls({"&base=develop": []})):
            self.assertIsNone(
                self.host.open_pull_request_for("acme/x", "feature/7-x", "develop")
            )

    def test_update_patches_the_body(self):
        calls = Calls({"/pulls/7": {}})

        with mock.patch.object(rest, "call", calls):
            self.host.update_pull_request("acme/x", 7, "new body")

        self.assertEqual(
            calls.seen,
            [
                (
                    "PATCH",
                    "https://api.github.com/repos/acme/x/pulls/7",
                    {"body": "new body"},
                )
            ],
        )

    def test_without_a_token_the_gh_cli_lists_and_edits(self):
        host = SourceGithub(repo="acme/x")
        seen: list[list[str]] = []

        def run(args, **kwargs):
            seen.append(args)
            out = (
                json.dumps([{"number": 7, "url": "https://github.com/acme/x/pull/7"}])
                if args[1] == "pr" and args[2] == "list"
                else ""
            )
            return subprocess.CompletedProcess(args, 0, stdout=out, stderr="")

        with (
            mock.patch("shutil.which", return_value="gh"),
            mock.patch("subprocess.run", run),
        ):
            found = host.open_pull_request_for("acme/x", "feature/7-x", "develop")
            host.update_pull_request("acme/x", 7, "new body")

        self.assertEqual(found.number, 7)
        self.assertEqual(
            seen[0][:7],
            ["gh", "pr", "list", "--head", "feature/7-x", "--base", "develop"],
        )
        self.assertEqual(seen[1][:5], ["gh", "pr", "edit", "7", "--body"])


class GithubMergedTest(unittest.TestCase):
    def test_finds_a_closed_pull_request_only_when_it_was_merged(self):
        host = SourceGithub(repo="acme/x", token="ghp")
        rows = [
            {
                "number": 5,
                "html_url": "https://github.com/acme/x/pull/5",
                "merged_at": None,
                "head": {"sha": "abc"},
            },
            {
                "number": 4,
                "html_url": "https://github.com/acme/x/pull/4",
                "merged_at": "2026-12-01T10:00:00Z",
                "head": {"sha": "abc"},
            },
            {
                "number": 3,
                "html_url": "https://github.com/acme/x/pull/3",
                "merged_at": "2026-11-01T10:00:00Z",
                "head": {"sha": "old"},
            },
        ]
        calls = Calls({"&base=develop": rows})

        with mock.patch.object(rest, "call", calls):
            found = host.merged_pull_request_for(
                "acme/x", "feature/7-x", "develop", "abc"
            )
            stale = host.merged_pull_request_for(
                "acme/x", "feature/7-x", "develop", "newer"
            )

        self.assertEqual(found.number, 4)
        self.assertIsNone(stale)
        self.assertIn("head=acme%3Afeature%2F7-x", calls.seen[0][1])

    def test_none_when_nothing_was_merged(self):
        host = SourceGithub(repo="acme/x", token="ghp")
        rows = [
            {"number": 5, "html_url": "u", "merged_at": None, "head": {"sha": "abc"}}
        ]

        with mock.patch.object(rest, "call", Calls({"&base=develop": rows})):
            self.assertIsNone(
                host.merged_pull_request_for("acme/x", "feature/7-x", "develop", "abc")
            )

    def test_without_a_token_the_gh_cli_lists_merged(self):
        host = SourceGithub(repo="acme/x")
        seen: list[list[str]] = []

        def run(args, **kwargs):
            seen.append(args)

            return subprocess.CompletedProcess(
                args,
                0,
                stdout=json.dumps([{"number": 4, "url": "u", "headRefOid": "abc"}]),
                stderr="",
            )

        with (
            mock.patch("shutil.which", return_value="gh"),
            mock.patch("subprocess.run", run),
        ):
            found = host.merged_pull_request_for(
                "acme/x", "feature/7-x", "develop", "abc"
            )

        self.assertEqual(found.number, 4)
        self.assertIn("merged", seen[0])


class GitlabUpdatesTest(unittest.TestCase):
    def setUp(self):
        self.host = SourceGitlab(repo="acme/x", token="glpat")

    def test_finds_the_open_merge_request_and_updates_its_description(self):
        calls = Calls(
            {
                "&target_branch=develop": [
                    {
                        "iid": 3,
                        "web_url": "https://gitlab.com/acme/x/-/merge_requests/3",
                    }
                ],
                "/merge_requests/3": {},
            }
        )

        with mock.patch.object(rest, "call", calls):
            found = self.host.open_pull_request_for("acme/x", "feature/7-x", "develop")
            self.host.update_pull_request("acme/x", 3, "new body")

        self.assertEqual((found.number, found.existing), (3, True))
        self.assertIn("source_branch=feature%2F7-x", calls.seen[0][1])
        self.assertEqual(calls.seen[1][0], "PUT")
        self.assertEqual(calls.seen[1][2], {"description": "new body"})


class GitlabMergedTest(unittest.TestCase):
    def test_finds_a_merged_merge_request(self):
        host = SourceGitlab(repo="acme/x", token="glpat")
        rows = [
            {"iid": 3, "web_url": "u", "sha": "abc"},
            {"iid": 2, "web_url": "u", "sha": "old"},
        ]
        calls = Calls({"&target_branch=develop": rows})

        with mock.patch.object(rest, "call", calls):
            found = host.merged_pull_request_for(
                "acme/x", "feature/7-x", "develop", "abc"
            )
            stale = host.merged_pull_request_for(
                "acme/x", "feature/7-x", "develop", "newer"
            )

        self.assertEqual(found.number, 3)
        self.assertIsNone(stale)
        self.assertIn("source_branch=feature%2F7-x", calls.seen[0][1])


class CapabilityTest(unittest.TestCase):
    def test_github_and_gitlab_update_pull_requests(self):
        for kind in ("github", "gitlab"):
            self.assertIsInstance(
                build_source_host(kind, "acme/x", token="t"), UpdatesPullRequests
            )
            self.assertIsInstance(
                build_source_host(kind, "acme/x", token="t"), FindsMergedPullRequests
            )
