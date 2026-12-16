from __future__ import annotations

import unittest
from unittest import mock

from action_platform.core.context import IssueRef
from app.api.ratelimit import RateLimiter
from app.core.db.counters import MemoryCounters
from app.core.errors import Refused
from app.schemas.feedback import FeedbackRequest
from app.services.feedback import FeedbackService, Reported, redact

ENV = {"AP_FEEDBACK_REPO": "acme/platform", "AP_FEEDBACK_TOKEN": "t0ken"}
MAIN = "actionplatform/action-platform"


class FakeHost:
    def __init__(self) -> None:
        self.issues: list[tuple] = []

    def create_issue(self, repo, title, body, labels=None):
        self.issues.append((repo, title, body, labels))

        return IssueRef(number=len(self.issues), url=f"https://x/{len(self.issues)}")


def report(**changes) -> FeedbackRequest:
    fields = {
        "kind": "bug",
        "title": "releases_create answers 500",
        "what_happened": "the call answered 500 after the branch was pushed",
    }

    return FeedbackRequest(**{**fields, **changes})


class FeedbackServiceTest(unittest.TestCase):
    def setUp(self):
        self.host = FakeHost()
        patch = mock.patch("app.services.feedback.build_source_host")
        self.build = patch.start()
        self.build.return_value = self.host
        self.addCleanup(patch.stop)

    def service(self, env=ENV, limit=10, token=None) -> FeedbackService:
        return FeedbackService(
            env,
            RateLimiter("feedback", limit, 3600, MemoryCounters()),
            Reported(),
            lambda repo: token,
        )

    def test_a_report_becomes_an_issue_on_the_configured_repository(self):
        result = self.service().send("u1", report(tool="releases_create"))

        repo, title, body, labels = self.host.issues[0]

        self.assertEqual((result.number, result.duplicate), (1, False))
        self.assertEqual(repo, "acme/platform")
        self.assertEqual(title, "releases_create answers 500")
        self.assertEqual(labels, ["agent-feedback", "bug"])
        self.assertIn("## What happened", body)
        self.assertIn("## Tool\nreleases_create", body)
        self.build.assert_called_once_with("github", "acme/platform", token="t0ken")

    def test_the_same_report_answers_the_first_issue(self):
        service = self.service()
        first = service.send("u1", report())
        again = service.send("u2", report(title="  RELEASES_create answers 500 "))

        self.assertEqual(len(self.host.issues), 1)
        self.assertEqual((again.number, again.duplicate), (first.number, True))

    def test_a_different_report_opens_another_issue(self):
        service = self.service()
        service.send("u1", report())
        service.send("u1", report(kind="idea", title="a tool to prune branches"))

        self.assertEqual(len(self.host.issues), 2)

    def test_secrets_and_emails_never_reach_the_issue(self):
        text = (
            "token=abc123def456 ghp_abcdefghijklmnopqrstuvwxyz0123 "
            "Authorization: Bearer abcdefghijklmnop ana@acme.io "
            "AKIAABCDEFGHIJKLMNOP"
        )
        self.service().send("u1", report(what_happened=text, steps=text))

        body = self.host.issues[0][2]

        for secret in (
            "abc123def456",
            "ghp_",
            "abcdefghijklmnop",
            "ana@acme.io",
            "AKIA",
        ):
            self.assertNotIn(secret, body)

        self.assertIn("token=[redacted]", body)

    def test_the_title_is_redacted_too(self):
        self.service().send("u1", report(title="fails for ana@acme.io on release"))

        self.assertNotIn("ana@acme.io", self.host.issues[0][1])

    def test_without_settings_it_files_on_the_main_repository_with_the_platforms_token(
        self,
    ):
        seen = []

        def token_of(repo):
            seen.append(repo)

            return "held"

        service = FeedbackService(
            {},
            RateLimiter("feedback", 10, 3600, MemoryCounters()),
            Reported(),
            token_of,
        )
        service.send("u1", report())

        self.assertEqual(seen, [MAIN])
        self.assertEqual(self.host.issues[0][0], MAIN)
        self.build.assert_called_once_with("github", MAIN, token="held")

    def test_a_platform_that_holds_no_token_for_the_repository_does_not_file(self):
        with self.assertRaises(Refused) as error:
            self.service({}).send("u1", report())

        self.assertEqual(error.exception.status, 503)
        self.assertIn(MAIN, str(error.exception))
        self.assertEqual(self.host.issues, [])

    def test_a_caller_is_limited(self):
        service = self.service(limit=1)
        service.send("u1", report())

        with self.assertRaises(Refused) as error:
            service.send("u1", report(title="another problem altogether"))

        self.assertEqual(error.exception.status, 429)
        self.assertIn("1 per hour, retry in", str(error.exception))

        service.send("u2", report(title="another problem altogether"))

    def test_without_a_token_the_refusal_names_the_local_tool(self):
        with self.assertRaises(Refused) as error:
            self.service(env={}).send("u1", report())

        self.assertEqual(error.exception.status, 503)
        self.assertIn("`feedback_send`", str(error.exception))

    def test_a_host_that_cannot_open_issues_is_refused(self):
        self.build.return_value = object()

        with self.assertRaises(Exception) as error:
            self.service().send("u1", report())

        self.assertIn("does not open issues", str(error.exception))


class RedactTest(unittest.TestCase):
    def test_plain_text_is_kept(self):
        text = "releases_create answered 502 on compare/master...sha"

        self.assertEqual(redact(text), text)
