"""Opening an issue on the app's code host through the gate: app.flow and the write scope, the number answered, a host without a tracker saying so."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.core.context import IssueRef
from tests.test_clone_free import CloneFreeCase, HostRepository

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


class TrackingHost(HostRepository):
    def __init__(self) -> None:
        super().__init__()
        self.opened: list[tuple] = []

    def create_issue(self, repo, title, body, labels=None):
        self.opened.append((repo, title, body, labels))

        return IssueRef(number=42, url="https://github.com/acme/demo/issues/42")


@unittest.skipUnless(TestClient, "fastapi is not installed")
class IssuesTest(CloneFreeCase):
    def setUp(self):
        super().setUp()
        self.host = TrackingHost()

    def patches(self) -> list:
        return super().patches() + [
            mock.patch(
                "app.services.activity.issues.build_source_host",
                side_effect=lambda *a, **k: self.host,
            ),
        ]

    def open(self, body: dict, token: str | None = None):
        return self.client.post(
            "/api/v1/projects/-/apps/a1/issues", json=body, headers=self.h(token)
        )

    def test_the_issue_is_opened_and_its_number_answered(self):
        res = self.open(
            {"title": "fix(deps): bump axios", "body": "CVE-1", "labels": ["security"]}
        )

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(res.json()["number"], 42)
        self.assertEqual(
            self.host.opened,
            [("acme/demo", "fix(deps): bump axios", "CVE-1", ["security"])],
        )

    def test_a_title_is_required(self):
        self.assertEqual(self.open({"title": ""}).status_code, 422)

    def test_a_read_only_token_is_refused(self):
        res = self.open({"title": "t"}, self.token("read"))

        self.assertEqual(res.status_code, 403, res.text)
        self.assertIn("app.flow", res.json()["detail"])
        self.assertEqual(self.host.opened, [])

    def test_a_viewer_is_refused(self):
        from app.core.db.models import Member

        with self.app.state.db.session() as s:
            s.query(Member).filter_by(user_id=self.user_id).update({"role": "viewer"})

        self.assertEqual(self.open({"title": "t"}).status_code, 403)

    def test_a_host_without_a_tracker_says_so(self):
        self.host = HostRepository()

        res = self.open({"title": "t"})

        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn("does not open issues on github", res.json()["detail"])
