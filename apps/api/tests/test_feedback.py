"""POST /api/v1/feedback files what an agent reports as an issue on the platform's repository, for any signed-in caller."""

from __future__ import annotations

from unittest import mock

from action_platform.core.context import IssueRef
from tests.test_access import GateCase

URL = "/api/v1/feedback"
REPORT = {
    "kind": "friction",
    "title": "Reading one run takes three calls",
    "what_happened": "pipelines_runs, pipelines_logs and pipelines_get to read one run",
}


class FakeHost:
    def __init__(self) -> None:
        self.issues: list[tuple] = []

    def create_issue(self, repo, title, body, labels=None):
        self.issues.append((repo, title, body, labels))

        return IssueRef(number=41, url="https://github.com/acme/platform/issues/41")


class FeedbackRouteTest(GateCase):
    def setUp(self):
        super().setUp()
        from app.api.routes import feedback

        feedback.LIMITER.hits.clear()
        feedback.REPORTED.found.clear()
        self.host = FakeHost()
        env = mock.patch.dict(
            "os.environ", {"AP_FEEDBACK_REPO": "", "AP_FEEDBACK_TOKEN": ""}
        )
        token = mock.patch(
            "app.services.feedback.TrackerToken.__call__", return_value="t0ken"
        )
        self.token = token.start()
        self.addCleanup(token.stop)
        build = mock.patch(
            "app.services.feedback.build_source_host", return_value=self.host
        )
        env.start()
        build.start()
        self.addCleanup(env.stop)
        self.addCleanup(build.stop)

    def post(self, body: dict | None = None, token: str | None = None):
        return self.client.post(URL, json=body or REPORT, headers=self.h(token))

    def test_a_signed_in_caller_files_an_issue(self):
        res = self.post()

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(
            res.json(),
            {
                "number": 41,
                "url": "https://github.com/acme/platform/issues/41",
                "duplicate": False,
            },
        )
        self.assertEqual(self.host.issues[0][0], "actionplatform/action-platform")

    def test_the_issue_names_no_organization(self):
        self.post()

        text = " ".join(str(part) for part in self.host.issues[0])

        self.assertNotIn(self.org["id"], text)

    def test_the_same_report_twice_opens_one_issue(self):
        self.post()
        res = self.post()

        self.assertTrue(res.json()["duplicate"])
        self.assertEqual(len(self.host.issues), 1)

    def test_a_caller_without_a_session_is_refused(self):
        res = self.client.post(URL, json=REPORT)

        self.assertEqual(res.status_code, 401)
        self.assertEqual(self.host.issues, [])

    def test_a_report_with_an_unknown_kind_is_refused(self):
        res = self.post({**REPORT, "kind": "rant"})

        self.assertEqual(res.status_code, 422)

    def test_a_platform_holding_no_token_answers_it_is_not_enabled(self):
        self.token.return_value = None
        res = self.post()

        self.assertEqual(res.status_code, 503)
        self.assertIn("not enabled", res.text)

    def test_a_caller_sending_too_much_is_limited(self):
        from app.api.routes import feedback

        feedback.LIMITER.limit = 1
        self.addCleanup(setattr, feedback.LIMITER, "limit", 10)
        self.post()

        res = self.post({**REPORT, "title": "Another problem altogether"})

        self.assertEqual(res.status_code, 429)
