"""action_platform.providers.source — pull requests, issues and a release body described by number and tag."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.abc.source_host import DescribesChanges
from action_platform.providers.source import rest
from action_platform.providers.source.bitbucket import SourceBitbucket
from action_platform.providers.source.github import SourceGithub
from action_platform.providers.source.gitlab import SourceGitlab


class Answers:
    def __init__(self, answers):
        self.answers = answers
        self.seen: list[tuple] = []

    def __call__(self, method, url, headers, body=None, ok=(200, 201, 204)):
        self.seen.append((method, url, body))

        for part, answer in self.answers.items():
            if part in url and (answer is not None or method == "GET"):
                if isinstance(answer, Exception):
                    raise answer

                return answer

        raise rest.Missing("404")


class GithubDescribesTest(unittest.TestCase):
    def setUp(self):
        self.host = SourceGithub(repo="a/b", token="t")

    def test_a_pull_request_and_an_issue_by_number(self):
        answers = Answers(
            {
                "/pulls/7": {
                    "number": 7,
                    "title": "feat: login",
                    "body": "Closes #3",
                    "html_url": "https://github.com/a/b/pull/7",
                },
                "/issues/3": {"number": 3, "title": "Login", "body": None},
            }
        )

        with mock.patch.object(rest, "call", answers):
            pr = self.host.change_request("a/b", 7)
            issue = self.host.issue("a/b", 3)
            gone = self.host.change_request("a/b", 99)

        self.assertEqual(
            (pr.number, pr.title, pr.body), (7, "feat: login", "Closes #3")
        )
        self.assertEqual((issue.title, issue.body, issue.url), ("Login", "", None))
        self.assertIsNone(gone)

    def test_the_release_of_a_tag_is_read_and_its_body_replaced(self):
        answers = Answers(
            {"/releases/tags/v1.0.0": {"id": 42, "tag_name": "v1.0.0", "body": "old"}}
        )

        with mock.patch.object(rest, "call", answers):
            found = self.host.release_of("a/b", "v1.0.0")
            missing = self.host.release_of("a/b", "v9.0.0")
            answers.answers["/releases/42"] = {}
            self.host.update_release("a/b", "v1.0.0", "new")

        self.assertEqual(found.body, "old")
        self.assertIsNone(missing)
        method, url, body = answers.seen[-1]
        self.assertEqual(
            (method, url, body),
            ("PATCH", "https://api.github.com/repos/a/b/releases/42", {"body": "new"}),
        )

    def test_a_commit_keeps_its_whole_message(self):
        with mock.patch.object(
            rest,
            "call",
            return_value={
                "commits": [
                    {
                        "sha": "a",
                        "commit": {
                            "message": "feat!: x\n\nBREAKING CHANGE: y",
                            "author": {},
                        },
                    }
                ]
            },
        ):
            row = self.host.compare("a/b", "v1", "main")[0]

        self.assertEqual(
            (row.subject, row.message), ("feat!: x", "feat!: x\n\nBREAKING CHANGE: y")
        )


class GitlabDescribesTest(unittest.TestCase):
    def setUp(self):
        self.host = SourceGitlab(repo="g/r", token="t")

    def test_a_merge_request_and_an_issue_by_iid(self):
        answers = Answers(
            {
                "/merge_requests/5": {
                    "iid": 5,
                    "title": "fix: crash",
                    "description": "Closes #2",
                    "web_url": "https://gitlab.com/g/r/-/merge_requests/5",
                },
                "/issues/2": {"iid": 2, "title": "Crash", "description": "x"},
            }
        )

        with mock.patch.object(rest, "call", answers):
            mr = self.host.change_request("g/r", 5)
            issue = self.host.issue("g/r", 2)

        self.assertEqual((mr.number, mr.body), (5, "Closes #2"))
        self.assertEqual(issue.title, "Crash")

    def test_the_release_description_is_read_and_replaced(self):
        answers = Answers(
            {"/releases/v1.0.0": {"tag_name": "v1.0.0", "description": "old"}}
        )

        with mock.patch.object(rest, "call", answers):
            found = self.host.release_of("g/r", "v1.0.0")
            self.host.update_release("g/r", "v1.0.0", "new")

        self.assertEqual(found.body, "old")
        method, url, body = answers.seen[-1]
        self.assertEqual((method, body), ("PUT", {"description": "new"}))
        self.assertTrue(url.endswith("/projects/g%2Fr/releases/v1.0.0"))


class CapabilityTest(unittest.TestCase):
    def test_github_and_gitlab_describe_changes_bitbucket_does_not(self):
        self.assertIsInstance(SourceGithub(repo="a/b"), DescribesChanges)
        self.assertIsInstance(SourceGitlab(repo="a/b"), DescribesChanges)
        self.assertNotIsInstance(
            SourceBitbucket(repo="a/b", token="t"), DescribesChanges
        )


class GithubRepositoryTest(unittest.TestCase):
    def setUp(self):
        self.host = SourceGithub(repo="a/b", token="t")

    def test_the_current_name_of_a_renamed_repository(self):
        answers = Answers(
            {
                "/repos/a/b": {
                    "full_name": "c/d",
                    "clone_url": "https://github.com/c/d.git",
                    "default_branch": "main",
                }
            }
        )

        with mock.patch.object(rest, "call", answers):
            found = self.host.repository("a/b")

        self.assertIsNotNone(found)
        self.assertEqual(
            (found.full_name, found.clone_url, found.default_branch),
            ("c/d", "https://github.com/c/d.git", "main"),
        )

    def test_an_unknown_repository_is_none(self):
        with mock.patch.object(rest, "call", Answers({})):
            self.assertIsNone(self.host.repository("a/b"))

    def test_only_github_describes_a_repository(self):
        from action_platform.abc.source_host import DescribesRepository

        self.assertIsInstance(self.host, DescribesRepository)
        self.assertNotIsInstance(
            SourceGitlab(repo="a/b", token="t"), DescribesRepository
        )
        self.assertNotIsInstance(
            SourceBitbucket(repo="a/b", username="u", token="t"), DescribesRepository
        )
