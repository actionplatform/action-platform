"""Agent sessions on an app: opening, listing, changing and closing them, who may do each and what a closed session refuses."""

from __future__ import annotations

import unittest

from tests.roles import ROLES, RoleCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

BASE = "/api/v1/projects/p1/apps/a1/agent-sessions"
WRITERS = ("owner", "admin", "maintainer", "deployer", "developer")
SESSION = {
    "provider": "Claude-Code",
    "model": "opus",
    "issue": "42",
    "branch": "feature/42-login",
    "title": "Login with passkeys",
}


@unittest.skipUnless(TestClient, "fastapi is not installed")
class SessionsCase(RoleCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.as_role("owner")

    def open(self, **body) -> dict:
        res = self.client.post(BASE, json={**SESSION, **body}, headers=self.h())
        assert res.status_code == 201, res.text

        return res.json()

    def hand_to_someone_else(self, session_id: str) -> None:
        from app.modules.agents.models import AgentSession

        with self.app.state.db.session() as s:
            s.get(AgentSession, session_id).actor_id = "someone-else"


class LifecycleTest(SessionsCase):
    def test_a_session_opens_running_for_the_tokens_person(self):
        made = self.open()

        self.assertEqual(made["status"], "running")
        self.assertEqual(made["provider"], "claude-code")
        self.assertEqual(made["actor_id"], self.user_id)
        self.assertEqual(made["actor_name"], "Ana")
        self.assertEqual(made["app_id"], "a1")
        self.assertIsNone(made["closed_at"])

        got = self.client.get(f"{BASE}/{made['id']}", headers=self.h())
        self.assertEqual(got.json()["title"], SESSION["title"])

    def test_a_session_waits_and_closes_with_a_summary(self):
        made = self.open()

        waiting = self.client.patch(
            f"{BASE}/{made['id']}", json={"status": "waiting"}, headers=self.h()
        )
        self.assertEqual(waiting.json()["status"], "waiting")

        closed = self.client.post(
            f"{BASE}/{made['id']}/close",
            json={"status": "done", "summary": "Use the **v2** endpoint."},
            headers=self.h(),
        )
        self.assertEqual(closed.status_code, 200, closed.text)
        self.assertEqual(closed.json()["status"], "done")
        self.assertEqual(closed.json()["summary"], "Use the **v2** endpoint.")
        self.assertIsNotNone(closed.json()["closed_at"])

    def test_a_closed_session_refuses_changes_and_a_second_close(self):
        made = self.open()
        url = f"{BASE}/{made['id']}"
        self.client.post(url + "/close", json={"status": "failed"}, headers=self.h())

        again = self.client.post(
            url + "/close", json={"status": "done"}, headers=self.h()
        )
        changed = self.client.patch(url, json={"title": "x"}, headers=self.h())

        self.assertEqual(again.status_code, 409)
        self.assertEqual(changed.status_code, 409)

    def test_close_takes_only_a_closing_status(self):
        made = self.open()

        res = self.client.post(
            f"{BASE}/{made['id']}/close", json={"status": "running"}, headers=self.h()
        )

        self.assertEqual(res.status_code, 422)

    def test_the_list_filters_by_status_and_actor(self):
        first = self.open(title="First")
        self.open(title="Second")
        self.client.post(
            f"{BASE}/{first['id']}/close", json={"status": "done"}, headers=self.h()
        )

        def titles(**params) -> list[str]:
            res = self.client.get(BASE, params=params, headers=self.h())
            assert res.status_code == 200, res.text

            return [s["title"] for s in res.json()["items"]]

        self.assertEqual(set(titles()), {"First", "Second"})
        self.assertEqual(titles(status="open"), ["Second"])
        self.assertEqual(titles(status="closed"), ["First"])
        self.assertEqual(titles(status="done"), ["First"])
        self.assertEqual(len(titles(actor="me")), 2)
        self.assertEqual(titles(actor="nobody"), [])
        self.assertEqual(
            self.client.get(
                BASE, params={"status": "odd"}, headers=self.h()
            ).status_code,
            400,
        )

    def test_an_unknown_app_or_session_is_not_found(self):
        self.assertEqual(
            self.client.get(
                "/api/v1/projects/p1/apps/nope/agent-sessions", headers=self.h()
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(f"{BASE}/nope", headers=self.h()).status_code, 404
        )


class PermissionTest(SessionsCase):
    def test_each_role_reads_and_only_writers_open(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                listed = self.client.get(BASE, headers=self.h())
                opened = self.client.post(BASE, json=SESSION, headers=self.h())

                self.assertEqual(listed.status_code, self.expected(role, ROLES[:-1]))
                self.assertEqual(
                    opened.status_code, self.expected(role, WRITERS, 201), opened.text
                )

                if listed.status_code == 200:
                    self.assertEqual(listed.json()["can_write"], role in WRITERS)

    def test_a_read_token_lists_but_does_not_open(self):
        token = self.token("read")

        self.assertEqual(self.client.get(BASE, headers=self.h(token)).status_code, 200)
        self.assertEqual(
            self.client.post(BASE, json=SESSION, headers=self.h(token)).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                BASE, json=SESSION, headers=self.h(self.token("read write"))
            ).status_code,
            201,
        )

    def test_only_the_actor_or_a_maintainer_closes_a_session(self):
        made = self.open()
        self.hand_to_someone_else(made["id"])
        url = f"{BASE}/{made['id']}/close"

        self.as_role("developer")
        refused = self.client.post(url, json={"status": "done"}, headers=self.h())

        self.as_role("maintainer")
        closed = self.client.post(url, json={"status": "done"}, headers=self.h())

        self.assertEqual(refused.status_code, 403, refused.text)
        self.assertEqual(closed.status_code, 200, closed.text)

    def test_another_organization_does_not_see_the_sessions(self):
        self.open()
        bob = self.outsider()

        self.assertEqual(self.client.get(BASE, headers=self.h(bob)).status_code, 404)


class AppRemovedTest(SessionsCase):
    def remove_app(self) -> None:
        from app.core.db.models import App

        with self.app.state.db.session() as s:
            s.delete(s.get(App, "a1"))

    def test_the_removal_preview_counts_the_open_sessions(self):
        self.open()
        closed = self.open()
        self.client.post(
            f"{BASE}/{closed['id']}/close", json={"status": "done"}, headers=self.h()
        )

        res = self.client.get("/api/v1/projects/p1/apps/a1/removal", headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["open_sessions"], 1)
        self.assertTrue(
            any("1 open agent session" in w for w in res.json()["warnings"])
        )

    def test_a_session_outlives_its_app(self):
        made = self.open()
        self.remove_app()

        got = self.client.get(f"{BASE}/{made['id']}", headers=self.h())

        self.assertEqual(got.status_code, 200, got.text)
        self.assertTrue(got.json()["app_removed"])
        self.assertEqual(got.json()["app_id"], "a1")

        recorded = self.client.post(
            f"{BASE}/{made['id']}/events",
            json={"kind": "note", "title": "App removed"},
            headers=self.h(),
        )

        self.assertEqual(recorded.status_code, 201, recorded.text)

        events = self.client.get(f"{BASE}/{made['id']}/events", headers=self.h())

        self.assertEqual([e["title"] for e in events.json()["items"]], ["App removed"])

        by_org = self.client.get(
            f"/api/v1/agent-sessions/{made['id']}", headers=self.h()
        )

        self.assertEqual(by_org.status_code, 200, by_org.text)
        self.assertTrue(by_org.json()["app_removed"])

        org_record = self.client.post(
            f"/api/v1/agent-sessions/{made['id']}/events",
            json={"kind": "note", "title": "Still here"},
            headers=self.h(),
        )

        self.assertEqual(org_record.status_code, 201, org_record.text)

        closed = self.client.post(
            f"{BASE}/{made['id']}/close",
            json={"status": "done", "summary": "Moved on"},
            headers=self.h(),
        )

        self.assertEqual(closed.status_code, 200, closed.text)
        self.assertEqual(closed.json()["status"], "done")
        self.assertIsNone(closed.json()["proposal_id"])

    def test_a_session_of_another_live_app_is_not_reached_through_a_removed_one(self):
        made = self.open()

        got = self.client.get(f"/api/v1/agent-sessions/{made['id']}", headers=self.h())

        self.assertEqual(got.status_code, 404)
