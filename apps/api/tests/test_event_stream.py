"""The organization's event stream: sessions, pull requests, CI runs, deployments and approvals as Server-Sent Events, only on the apps the caller reaches, resumable from an event id."""

from __future__ import annotations

import json
import unittest
from datetime import datetime, timedelta

from tests.roles import RoleCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

STREAM = "/api/v1/events/stream"


def sessions_of(app: str, project: str) -> str:
    return f"/api/v1/projects/{project}/apps/{app}/agent-sessions"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class EventStreamTest(RoleCase):
    def setUp(self):
        super().setUp()
        self.register()

        from app.core.db.models import App, Project

        with self.app.state.db.session() as s:
            s.add(
                Project(id="p2", organization_id=self.org["id"], name="Ops", slug="ops")
            )
            s.add(App(id="a2", project_id="p2", registry_id="r-ops", name="ops"))

        self.as_role("owner")

    def events(self, token: str | None = None, **params) -> list[dict]:
        headers = self.h(token)
        last = params.pop("last_event_id", None)

        if last is not None:
            headers["Last-Event-ID"] = str(last)

        res = self.client.get(
            STREAM, params={"follow": "false", **params}, headers=headers
        )
        assert res.status_code == 200, res.text
        self.assertTrue(res.headers["content-type"].startswith("text/event-stream"))

        return [
            self.parse(block) for block in res.text.split("\n\n") if "data:" in block
        ]

    @staticmethod
    def parse(block: str) -> dict:
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        data = json.loads(fields["data"])
        assert str(data["id"]) == fields["id"] and data["kind"] == fields["event"]

        return data

    def open_session(self, app: str = "a1", project: str = "p1") -> str:
        res = self.client.post(
            sessions_of(app, project),
            json={"provider": "codex", "title": f"Work on {app}"},
            headers=self.h(),
        )
        assert res.status_code == 201, res.text

        return res.json()["id"]

    def test_a_session_is_created_updated_and_closed(self):
        session = self.open_session()
        base = sessions_of("a1", "p1")
        self.client.patch(
            f"{base}/{session}", json={"status": "waiting"}, headers=self.h()
        )
        self.client.post(
            f"{base}/{session}/close", json={"status": "done"}, headers=self.h()
        )

        found = self.events(after=0)

        self.assertEqual(
            [(e["kind"], e["status"]) for e in found],
            [
                ("session.created", "running"),
                ("session.updated", "waiting"),
                ("session.closed", "done"),
            ],
        )
        self.assertEqual({e["subject_id"] for e in found}, {session})
        self.assertEqual({e["app_id"] for e in found}, {"a1"})

    def test_pull_request_ci_run_deployment_and_approval_changes(self):
        from app.core.db.models import CiRun, Deployment, PullRequest
        from app.modules.governance.models import ApprovalRequest

        moment = datetime(2026, 1, 1)

        with self.app.state.db.session() as s:
            s.add(
                PullRequest(
                    id="pr1",
                    app_id="a1",
                    number=7,
                    title="feat: login",
                    url="https://example.com/pr/7",
                    head="feature/7",
                    base="develop",
                    state="open",
                    source="github",
                    created_at=moment,
                    updated_at=moment,
                )
            )
            s.add(
                CiRun(
                    id="ci1", app_id="a1", source="github", number=1, status="running"
                )
            )
            s.add(
                Deployment(
                    id="d1",
                    app_id="a1",
                    target="web",
                    kind="docker",
                    version="1.0.0",
                    status="running",
                    executor="local",
                    external_ref="d1",
                )
            )
            s.add(
                ApprovalRequest(
                    id="ap1",
                    organization_id=self.org["id"],
                    project_id="p1",
                    app_id="a1",
                    kind="deploy",
                    action="deploy",
                    title="Deploy 1.0.0 to prod",
                    expires_at=moment + timedelta(days=1),
                )
            )

        with self.app.state.db.session() as s:
            s.get(PullRequest, "pr1").state = "merged"
            s.get(CiRun, "ci1").status = "success"
            s.get(Deployment, "d1").status = "success"
            s.get(ApprovalRequest, "ap1").status = "approved"
            s.get(CiRun, "ci1").name = "build"

        kinds = [(e["kind"], e["status"]) for e in self.events(after=0)]

        self.assertEqual(
            sorted(kinds),
            sorted(
                [
                    ("pull_request.created", "open"),
                    ("ci_run.created", "running"),
                    ("deployment.created", "running"),
                    ("approval.created", "pending"),
                    ("pull_request.updated", "merged"),
                    ("ci_run.updated", "success"),
                    ("deployment.updated", "success"),
                    ("approval.updated", "approved"),
                ]
            ),
        )

    def test_a_change_that_rolls_back_leaves_no_event(self):
        from app.core.db.models import CiRun

        with self.assertRaises(RuntimeError), self.app.state.db.session() as s:
            s.add(
                CiRun(
                    id="ci1",
                    app_id="a1",
                    source="github",
                    number=1,
                    status="queued",
                )
            )
            s.flush()
            raise RuntimeError("rolled back")

        self.assertEqual(self.events(after=0), [])

    def test_a_member_never_receives_events_of_apps_it_cannot_see(self):
        self.open_session("a1", "p1")
        self.open_session("a2", "p2")
        self.as_role("developer")

        found = self.events(after=0)

        self.assertEqual([e["app_id"] for e in found], ["a1"])

    def test_a_member_of_no_team_receives_no_app_event(self):
        self.open_session("a1", "p1")
        self.as_role("teamless")

        self.assertEqual(self.events(after=0), [])

    def test_another_organization_receives_nothing(self):
        self.open_session("a1", "p1")
        outsider = self.outsider()

        self.assertEqual(self.events(outsider, after=0), [])

    def test_a_stream_resumes_after_the_last_event_id(self):
        first = self.open_session()
        second = self.open_session()
        (opened, _) = self.events(after=0)

        resumed = self.events(last_event_id=opened["id"])

        self.assertEqual(opened["subject_id"], first)
        self.assertEqual([e["subject_id"] for e in resumed], [second])
        self.assertEqual(
            [e["subject_id"] for e in self.events(after=opened["id"])], [second]
        )

    def test_without_a_cursor_it_starts_at_the_newest_event(self):
        self.open_session()

        self.assertEqual(self.events(), [])

    def test_an_anonymous_caller_is_refused(self):
        res = self.client.get(STREAM, params={"follow": "false"})

        self.assertEqual(res.status_code, 401)

    def test_a_followed_stream_closes_once_open_long_enough(self):
        from unittest import mock

        session = self.open_session()

        with mock.patch("app.modules.events.api.stream.OPEN_SECONDS", -1):
            res = self.client.get(STREAM, params={"after": 0}, headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        self.assertTrue(res.text.startswith("retry: 3000\n\n"))
        self.assertIn(f'"subject_id":"{session}"', res.text)
