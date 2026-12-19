"""Git-flow calls that name an open agent session become its events; the timeline, the events a client records itself and the app's activity feed carry them."""

from __future__ import annotations

import unittest
from unittest import mock

from tests.test_clone_free import CloneFreeCase
from tests.test_issues import TrackingHost

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

SESSIONS = "/api/v1/projects/p1/apps/a1/agent-sessions"
APP = "/api/v1/projects/-/apps/a1"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class SessionEventsTest(CloneFreeCase):
    def setUp(self):
        super().setUp()
        self.host = TrackingHost()
        res = self.client.post(
            SESSIONS,
            json={"provider": "codex", "title": "Bump axios", "issue": "42"},
            headers=self.h(),
        )
        assert res.status_code == 201, res.text
        self.agent = res.json()["id"]

    def patches(self) -> list:
        return super().patches() + [
            mock.patch(
                "app.services.activity.issues.build_source_host",
                side_effect=lambda *a, **k: self.host,
            ),
        ]

    def timeline(self, session: str | None = None) -> list[dict]:
        res = self.client.get(
            f"{SESSIONS}/{session or self.agent}/events", headers=self.h()
        )
        assert res.status_code == 200, res.text

        return res.json()["items"]

    def issue(self, **extra):
        return self.client.post(
            f"{APP}/issues",
            json={"title": "fix(deps): bump axios", **extra},
            headers=self.h(),
        )

    def test_an_issue_naming_the_session_is_its_event(self):
        res = self.issue(session_id=self.agent)

        self.assertEqual(res.status_code, 201, res.text)
        (event,) = self.timeline()
        self.assertEqual(event["kind"], "issue_created")
        self.assertEqual(event["title"], "opened issue #42 fix(deps): bump axios")
        self.assertEqual(event["actor_id"], self.user_id)
        self.assertEqual(event["status"], "done")

    def test_a_call_without_a_session_joins_the_callers_open_session(self):
        self.assertEqual(self.issue().status_code, 201)

        (event,) = self.timeline()
        self.assertEqual(event["kind"], "issue_created")
        self.assertEqual(event["actor_id"], self.user_id)

    def test_an_empty_session_id_opts_out(self):
        self.assertEqual(self.issue(session_id="").status_code, 201)

        self.assertEqual(self.timeline(), [])

    def test_the_newest_open_session_takes_the_event(self):
        newer = self.client.post(
            SESSIONS,
            json={"provider": "claude-code", "title": "Newer"},
            headers=self.h(),
        ).json()["id"]

        self.assertEqual(self.issue().status_code, 201)

        self.assertEqual(self.timeline(), [])
        self.assertEqual(len(self.timeline(newer)), 1)

    def test_a_closed_session_is_not_picked(self):
        self.client.post(
            f"{SESSIONS}/{self.agent}/close", json={"status": "done"}, headers=self.h()
        )

        self.assertEqual(self.issue().status_code, 201)
        self.assertEqual(self.host.opened[-1][1], "fix(deps): bump axios")

    def test_someone_elses_open_session_is_not_picked(self):
        from app.modules.agents.models import AgentSession

        with self.app.state.db.session() as s:
            s.get(AgentSession, self.agent).actor_id = "someone-else"

        self.assertEqual(self.issue().status_code, 201)

        self.assertEqual(self.timeline(), [])

    def test_a_failing_lookup_never_fails_the_call(self):
        with mock.patch(
            "app.modules.agents.services.sessions.SessionsService.current",
            side_effect=RuntimeError("boom"),
        ):
            res = self.issue()

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(self.timeline(), [])

    def test_a_failing_record_never_fails_the_call(self):
        with mock.patch(
            "app.services.access.planner.record", side_effect=RuntimeError("boom")
        ):
            res = self.issue()

        self.assertEqual(res.status_code, 201, res.text)

    def test_a_pull_request_carries_its_link(self):
        with mock.patch(
            "app.services.activity.flow.FlowService.open_pr",
            return_value={"number": 9, "url": "https://github.com/acme/demo/pull/9"},
        ):
            res = self.client.post(
                f"{APP}/pull-request",
                json={"title": "feat: login", "session_id": self.agent},
                headers=self.h(),
            )

        self.assertEqual(res.status_code, 201, res.text)
        (event,) = self.timeline()
        self.assertEqual(event["kind"], "pull_request_opened")
        self.assertEqual(event["url"], "https://github.com/acme/demo/pull/9")
        self.assertEqual(event["title"], "opened pull request #9 feat: login")

    def test_a_pull_request_without_a_session_joins_the_open_one(self):
        with mock.patch(
            "app.services.activity.flow.FlowService.open_pr",
            return_value={"number": 10, "url": "https://github.com/acme/demo/pull/10"},
        ):
            res = self.client.post(
                f"{APP}/pull-request", json={"title": "feat: logout"}, headers=self.h()
            )

        self.assertEqual(res.status_code, 201, res.text)
        (event,) = self.timeline()
        self.assertEqual(event["kind"], "pull_request_opened")
        self.assertEqual(event["title"], "opened pull request #10 feat: logout")

    def test_an_unknown_or_closed_session_refuses_the_call_before_it_runs(self):
        unknown = self.issue(session_id="nope")
        self.client.post(
            f"{SESSIONS}/{self.agent}/close", json={"status": "done"}, headers=self.h()
        )
        closed = self.issue(session_id=self.agent)

        self.assertEqual(unknown.status_code, 404, unknown.text)
        self.assertEqual(closed.status_code, 409, closed.text)
        self.assertEqual(self.host.opened, [])

    def test_someone_elses_session_takes_a_maintainer(self):
        from app.modules.agents.models import AgentSession

        with self.app.state.db.session() as s:
            s.get(AgentSession, self.agent).actor_id = "someone-else"

        self.team_role("developer")
        refused = self.issue(session_id=self.agent)

        self.assertEqual(refused.status_code, 403, refused.text)
        self.assertEqual(self.timeline(), [])

    def test_a_client_records_test_results_and_notes_in_order(self):
        for body in (
            {"kind": "test_result", "title": "pytest", "status": "passed"},
            {"kind": "note", "title": "Kept axios 1.x", "detail": "2.x drops Node 18"},
        ):
            res = self.client.post(
                f"{SESSIONS}/{self.agent}/events", json=body, headers=self.h()
            )
            self.assertEqual(res.status_code, 201, res.text)

        bad = self.client.post(
            f"{SESSIONS}/{self.agent}/events",
            json={"kind": "commit", "title": "x"},
            headers=self.h(),
        )

        self.assertEqual(bad.status_code, 422)
        self.assertEqual(
            [(e["kind"], e["title"]) for e in self.timeline()],
            [("test_result", "pytest"), ("note", "Kept axios 1.x")],
        )

    def test_a_client_records_milestones_reviews_decisions_and_blockers(self):
        kinds = ["milestone", "review", "decision", "blocker"]

        for kind in kinds:
            res = self.client.post(
                f"{SESSIONS}/{self.agent}/events",
                json={"kind": kind, "title": f"A {kind}"},
                headers=self.h(),
            )
            self.assertEqual(res.status_code, 201, res.text)

        self.assertEqual([e["kind"] for e in self.timeline()], kinds)

    def test_the_activity_feed_carries_sessions_and_their_events(self):
        self.issue(session_id=self.agent)
        activity = "/api/v1/projects/p1/apps/a1/activity"

        every = self.client.get(activity, headers=self.h()).json()["events"]
        only = self.client.get(
            activity, params={"kind": "session"}, headers=self.h()
        ).json()["events"]

        kinds = [e["kind"] for e in every]
        self.assertIn("session", kinds)
        self.assertIn("session_event", kinds)
        self.assertEqual({e["kind"] for e in only}, {"session", "session_event"})
        started = next(e for e in only if e["kind"] == "session")
        self.assertEqual(started["title"], "Ana started codex: Bump axios")
        self.assertEqual(started["app_id"], "a1")
