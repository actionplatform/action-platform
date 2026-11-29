"""action_platform.providers.source — a pull request's first commit, first review by someone else and approval, from each host's answer."""

from __future__ import annotations

import unittest
from datetime import datetime
from unittest import mock

from action_platform.providers.source.bitbucket import SourceBitbucket
from action_platform.providers.source.github import SourceGithub
from action_platform.providers.source.gitlab import SourceGitlab


class GithubReviewTest(unittest.TestCase):
    def test_first_commit_first_review_by_another_and_approval(self):
        commits = [
            {"commit": {"author": {"date": "2026-11-02T10:00:00Z"}}},
            {"commit": {"author": {"date": "2026-11-01T09:00:00Z"}}},
        ]
        reviews = [
            {
                "user": {"login": "ada"},
                "state": "COMMENTED",
                "submitted_at": "2026-11-03T08:00:00Z",
            },
            {"user": {"login": "bob"}, "state": "PENDING", "submitted_at": None},
            {
                "user": {"login": "bob"},
                "state": "COMMENTED",
                "submitted_at": "2026-11-04T08:00:00Z",
            },
            {
                "user": {"login": "eve"},
                "state": "APPROVED",
                "submitted_at": "2026-11-05T08:00:00Z",
            },
        ]
        host = SourceGithub(repo="acme/x", token="ghp")

        with (
            mock.patch(
                "action_platform.providers.source.github.rest.call",
                return_value=commits,
            ) as call,
            mock.patch(
                "action_platform.providers.source.github.rest.get_pages",
                return_value=reviews,
            ) as pages,
        ):
            found = host.pull_request_review("acme/x", 7, author="ada")

        self.assertEqual(found.first_commit_at, datetime(2026, 11, 1, 9))
        self.assertEqual(found.first_review_at, datetime(2026, 11, 4, 8))
        self.assertTrue(found.approved)
        self.assertIn("/repos/acme/x/pulls/7/commits", call.call_args.args[1])
        self.assertIn("/repos/acme/x/pulls/7/reviews", pages.call_args.args[0])

    def test_the_authors_own_approval_does_not_count(self):
        reviews = [
            {
                "user": {"login": "ada"},
                "state": "APPROVED",
                "submitted_at": "2026-11-03T08:00:00Z",
            }
        ]

        with (
            mock.patch(
                "action_platform.providers.source.github.rest.call", return_value=[]
            ),
            mock.patch(
                "action_platform.providers.source.github.rest.get_pages",
                return_value=reviews,
            ),
        ):
            found = SourceGithub(repo="acme/x", token="ghp").pull_request_review(
                "acme/x", 7, author="ada"
            )

        self.assertEqual(
            (found.first_commit_at, found.first_review_at, found.approved),
            (None, None, False),
        )


class GitlabReviewTest(unittest.TestCase):
    def test_notes_by_others_and_approvals(self):
        host = SourceGitlab(
            repo="acme/x", token="glpat", base_url="https://git.acme.io"
        )
        commits = [
            {"authored_date": "2026-11-02T10:00:00Z"},
            {"authored_date": "2026-11-01T10:00:00Z"},
        ]
        notes = [
            {"author": {"username": "ada"}, "created_at": "2026-11-02T11:00:00Z"},
            {"author": {"username": "bob"}, "created_at": "2026-11-03T11:00:00Z"},
        ]
        approvals = {"approved_by": [{"user": {"username": "bob"}}]}

        with (
            mock.patch(
                "action_platform.providers.source.gitlab.rest.get_pages",
                return_value=commits,
            ),
            mock.patch(
                "action_platform.providers.source.gitlab.rest.call",
                side_effect=[notes, approvals],
            ) as call,
        ):
            found = host.pull_request_review("acme/x", 3, author="ada")

        self.assertEqual(found.first_commit_at, datetime(2026, 11, 1, 10))
        self.assertEqual(found.first_review_at, datetime(2026, 11, 3, 11))
        self.assertTrue(found.approved)
        self.assertIn(
            "/projects/acme%2Fx/merge_requests/3/approvals",
            call.call_args_list[1].args[1],
        )


class BitbucketReviewTest(unittest.TestCase):
    def test_activity_approvals_and_comments_by_others(self):
        host = SourceBitbucket(repo="acme/x", token="app-pass", username="ada")
        commits = {"values": [{"date": "2026-11-01T10:00:00+00:00"}]}
        activity = {
            "values": [
                {
                    "approval": {
                        "user": {"display_name": "Bob"},
                        "date": "2026-11-04T10:00:00+00:00",
                    }
                },
                {
                    "comment": {
                        "user": {"display_name": "Ada"},
                        "created_on": "2026-11-02T10:00:00+00:00",
                    }
                },
                {
                    "comment": {
                        "user": {"display_name": "Eve"},
                        "created_on": "2026-11-03T10:00:00+00:00",
                    }
                },
                {"update": {"state": "OPEN"}},
            ]
        }

        with mock.patch(
            "action_platform.providers.source.bitbucket.rest.call",
            side_effect=[commits, activity],
        ):
            found = host.pull_request_review("acme/x", 9, author="Ada")

        self.assertEqual(found.first_commit_at, datetime(2026, 11, 1, 10))
        self.assertEqual(found.first_review_at, datetime(2026, 11, 3, 10))
        self.assertTrue(found.approved)

    def test_no_approval(self):
        host = SourceBitbucket(repo="acme/x", token="app-pass", username="ada")

        with mock.patch(
            "action_platform.providers.source.bitbucket.rest.call", side_effect=[{}, {}]
        ):
            found = host.pull_request_review("acme/x", 9, author="Ada")

        self.assertFalse(found.approved)
        self.assertIsNone(found.first_review_at)
