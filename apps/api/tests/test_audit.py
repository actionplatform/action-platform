"""Calls that run inline but leave the machine — an issue, a pull request, a commit — are recorded in the jobs a release leaves: who, on which app, what was asked without its credentials, what came back, when."""

from __future__ import annotations

import json
import unittest
from unittest import mock

from tests.test_clone_free import CloneFreeCase
from tests.test_issues import TrackingHost

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class AuditTest(CloneFreeCase):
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

    def jobs(self, kind: str) -> list[dict]:
        listed = self.client.get(
            "/api/v1/jobs", params={"app": self.registry_id}, headers=self.h()
        ).json()["items"]

        return [j for j in listed if j["kind"] == kind]

    def payload(self, job_id: str) -> dict:
        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            return json.loads(s.get(Job, job_id).payload)

    def test_an_issue_is_recorded_with_who_what_and_the_answer(self):
        res = self.client.post(
            "/api/v1/projects/-/apps/a1/issues",
            json={"title": "fix(deps): bump axios", "body": "CVE-1"},
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 201, res.text)

        (job,) = self.jobs("issue")

        self.assertEqual(job["status"], "done")
        self.assertEqual(job["by"], "Ana")
        self.assertEqual(job["result"]["number"], 42)
        self.assertIsNotNone(job["finished_at"])
        payload = self.payload(job["id"])
        self.assertEqual(payload["body"]["title"], "fix(deps): bump axios")
        self.assertEqual((payload["app_id"], payload["user_id"]), ("a1", self.user_id))
        self.assertNotIn("credentials", payload["body"])
        self.assertNotIn("ghp", json.dumps(payload))

    def test_a_refused_issue_leaves_no_record(self):
        from tests.test_clone_free import HostRepository

        self.host = HostRepository()
        res = self.client.post(
            "/api/v1/projects/-/apps/a1/issues", json={"title": "t"}, headers=self.h()
        )

        self.assertEqual(res.status_code, 400, res.text)
        self.assertEqual(self.jobs("issue"), [])

    def test_a_pull_request_is_recorded(self):
        with mock.patch(
            "app.services.activity.flow.FlowService.open_pr",
            return_value={"number": 9, "url": "https://github.com/acme/demo/pull/9"},
        ):
            res = self.client.post(
                "/api/v1/projects/-/apps/a1/pull-request",
                json={"title": "feat: login"},
                headers=self.h(),
            )

        self.assertEqual(res.status_code, 201, res.text)
        (job,) = self.jobs("pull_request")
        self.assertEqual(job["result"]["url"], "https://github.com/acme/demo/pull/9")
        self.assertEqual(self.payload(job["id"])["body"]["title"], "feat: login")

    def test_a_commit_and_the_pull_request_it_opened_are_recorded(self):
        answer = {
            "sha": "c1",
            "branch": "feature/7-login",
            "pushed": True,
            "pull_request": {
                "number": 10,
                "url": "https://github.com/acme/demo/pull/10",
            },
        }

        with mock.patch(
            "app.services.configuration.commit.CommitService.commit",
            return_value=answer,
        ):
            res = self.client.post(
                "/api/v1/projects/-/apps/a1/commit",
                json={"message": "feat: login", "pull_request": True},
                headers=self.h(),
            )

        self.assertEqual(res.status_code, 201, res.text)
        (job,) = self.jobs("commit")
        self.assertEqual(job["result"]["pull_request"]["number"], 10)
