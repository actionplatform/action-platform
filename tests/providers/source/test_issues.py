"""action_platform.providers.source — an issue opened on the host, answered with the number a branch takes."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.abc.source_host import CreatesIssues
from action_platform.providers.source import rest
from action_platform.providers.source.bitbucket import SourceBitbucket
from action_platform.providers.source.github import SourceGithub
from action_platform.providers.source.gitlab import SourceGitlab


class IssuesTest(unittest.TestCase):
    def call(self, answer):
        self.seen: list[tuple] = []

        def call(method, url, headers, body=None, ok=(200, 201, 204)):
            self.seen.append((method, url, body))

            return answer

        return mock.patch.object(rest, "call", call)

    def test_github_posts_title_body_and_labels(self):
        with self.call({"number": 12, "html_url": "https://github.com/a/b/issues/12"}):
            ref = SourceGithub(repo="a/b", token="t").create_issue(
                "a/b", "fix(deps): bump axios", "CVE-1", ["security"]
            )

        self.assertEqual(
            (ref.number, ref.url), (12, "https://github.com/a/b/issues/12")
        )
        method, url, body = self.seen[0]
        self.assertEqual(
            (method, url), ("POST", "https://api.github.com/repos/a/b/issues")
        )
        self.assertEqual(
            body,
            {"title": "fix(deps): bump axios", "body": "CVE-1", "labels": ["security"]},
        )

    def test_gitlab_answers_the_project_scoped_iid(self):
        with self.call(
            {"iid": 3, "id": 999, "web_url": "https://gitlab.com/g/s/r/-/issues/3"}
        ):
            ref = SourceGitlab(repo="g/s/r", token="t").create_issue(
                "g/s/r", "t", "b", ["security", "deps"]
            )

        self.assertEqual(ref.number, 3)
        method, url, body = self.seen[0]
        self.assertTrue(url.endswith("/projects/g%2Fs%2Fr/issues"))
        self.assertEqual(body["labels"], "security,deps")
        self.assertEqual(body["description"], "b")

    def test_bitbucket_does_not_create_issues(self):
        self.assertIsInstance(SourceGithub(repo="a/b"), CreatesIssues)
        self.assertIsInstance(SourceGitlab(repo="a/b"), CreatesIssues)
        self.assertNotIsInstance(SourceBitbucket(repo="a/b", token="t"), CreatesIssues)
