"""action_platform.providers.source — a label put on a pull (merge) request, created when the repository has none by that name, and False when the token may not."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.abc.source_host import LabelsPullRequests
from action_platform.core.exception import ProviderError
from action_platform.providers.source import rest
from action_platform.providers.source.bitbucket import SourceBitbucket
from action_platform.providers.source.github import SourceGithub
from action_platform.providers.source.gitlab import SourceGitlab


class LabelsTest(unittest.TestCase):
    def call(self, failures: dict[str, str] | None = None):
        self.seen: list[tuple] = []

        def call(method, url, headers, body=None, ok=(200, 201, 204)):
            self.seen.append((method, url, body))

            for part, error in (failures or {}).items():
                if url.endswith(part):
                    raise ProviderError(f"{method} {url} → {error}")

            return {}

        return mock.patch.object(rest, "call", call)

    def test_github_creates_the_label_then_puts_it_on_the_pull_request(self):
        with self.call():
            done = SourceGithub(repo="a/b", token="t").label_pull_request(
                "a/b", 90, "ai-fix", "6f42c1", "Fix with AI"
            )

        self.assertTrue(done)
        self.assertEqual(
            self.seen,
            [
                (
                    "POST",
                    "https://api.github.com/repos/a/b/labels",
                    {"name": "ai-fix", "color": "6f42c1", "description": "Fix with AI"},
                ),
                (
                    "POST",
                    "https://api.github.com/repos/a/b/issues/90/labels",
                    {"labels": ["ai-fix"]},
                ),
            ],
        )

    def test_github_uses_the_label_that_already_exists(self):
        with self.call({"/repos/a/b/labels": "422: already_exists"}):
            done = SourceGithub(repo="a/b", token="t").label_pull_request(
                "a/b", 90, "ai-fix"
            )

        self.assertTrue(done)
        self.assertEqual(len(self.seen), 2)

    def test_github_answers_false_when_the_token_may_not(self):
        with self.call({"/repos/a/b/labels": "403: forbidden"}):
            done = SourceGithub(repo="a/b", token="t").label_pull_request(
                "a/b", 90, "ai-fix"
            )

        self.assertFalse(done)

    def test_gitlab_adds_the_label_to_the_merge_request(self):
        with self.call({"g%2Fr/labels": "409: exists"}):
            done = SourceGitlab(repo="g/r", token="t").label_pull_request(
                "g/r", 4, "ai-fix"
            )

        self.assertTrue(done)
        method, url, body = self.seen[-1]
        self.assertEqual(method, "PUT")
        self.assertTrue(url.endswith("/projects/g%2Fr/merge_requests/4"))
        self.assertEqual(body, {"add_labels": "ai-fix"})

    def test_bitbucket_does_not_label(self):
        self.assertIsInstance(SourceGithub(repo="a/b"), LabelsPullRequests)
        self.assertIsInstance(SourceGitlab(repo="a/b"), LabelsPullRequests)
        self.assertNotIsInstance(
            SourceBitbucket(repo="a/b", token="t"), LabelsPullRequests
        )
