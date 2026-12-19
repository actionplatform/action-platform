"""Agent sessions of the organization alone: no app, real times kept, own-or-admin visibility, never another organization's, and idle sessions closed after 10 minutes."""

from __future__ import annotations

import unittest
from datetime import timedelta

from tests.roles import RoleCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

BASE = "/api/v1/agent-sessions"
APP = "/api/v1/projects/p1/apps/a1/agent-sessions"
SESSION = {
    "provider": "claude-code",
    "title": "Tidy dotfiles",
    "branch": "main",
    "repository": "https://github.com/acme/dotfiles.git",
}


@unittest.skipUnless(TestClient, "fastapi is not installed")
class OrganizationSessionsCase(RoleCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.as_role("owner")

    def open(self, headers: dict | None = None, **body) -> dict:
        res = self.client.post(
            BASE, json={**SESSION, **body}, headers=headers or self.h()
        )
        assert res.status_code == 201, res.text

        return res.json()

    def hand_to_someone_else(self, session_id: str) -> None:
        from app.modules.agents.models import AgentSession

        with self.app.state.db.session() as s:
            s.get(AgentSession, session_id).actor_id = "someone-else"

    def age(self, session_id: str, minutes: int) -> None:
        from app.core.shared.clock import now
        from app.modules.agents.models import AgentSession

        with self.app.state.db.session() as s:
            s.get(AgentSession, session_id).updated_at = now() - timedelta(
                minutes=minutes
            )


class LifecycleTest(OrganizationSessionsCase):
    def test_a_session_opens_without_an_app(self):
        made = self.open()

        self.assertIsNone(made["app_id"])
        self.assertIsNone(made["project_id"])
        self.assertEqual(made["repository"], SESSION["repository"])
        self.assertEqual(made["status"], "running")

        got = self.client.get(f"{BASE}/{made['id']}", headers=self.h())
        self.assertEqual(got.status_code, 200, got.text)

    def test_spooled_times_are_kept_and_clamped(self):
        made = self.open(started_at="2026-01-02T03:04:05Z")
        self.assertTrue(made["created_at"].startswith("2026-01-02T03:04:05"))

        closed = self.client.post(
            f"{BASE}/{made['id']}/close",
            json={"status": "done", "closed_at": "2026-01-02T05:00:00+00:00"},
            headers=self.h(),
        )
        self.assertEqual(closed.status_code, 200, closed.text)
        self.assertTrue(closed.json()["closed_at"].startswith("2026-01-02T05:00:00"))

        future = self.open(started_at="2999-01-01T00:00:00Z")
        self.assertFalse(future["created_at"].startswith("2999"))

    def test_a_close_before_the_start_is_moved_to_the_start(self):
        made = self.open(started_at="2026-01-02T03:04:05Z")
        closed = self.client.post(
            f"{BASE}/{made['id']}/close",
            json={"status": "done", "closed_at": "2020-01-01T00:00:00Z"},
            headers=self.h(),
        ).json()

        self.assertEqual(closed["closed_at"], made["created_at"])

    def test_the_list_pages_and_searches(self):
        for n in range(3):
            self.open(title=f"Chore {n}")

        self.open(title="Fix the printer")
        page = self.client.get(BASE, params={"per": 2}, headers=self.h()).json()

        self.assertEqual(page["total"], 4)
        self.assertEqual(len(page["items"]), 2)
        self.assertTrue(page["can_write"])

        found = self.client.get(BASE, params={"q": "printer"}, headers=self.h()).json()
        self.assertEqual([i["title"] for i in found["items"]], ["Fix the printer"])

    def test_events_record_and_list(self):
        made = self.open()
        url = f"{BASE}/{made['id']}/events"
        res = self.client.post(
            url, json={"kind": "note", "title": "hi"}, headers=self.h()
        )

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(len(self.client.get(url, headers=self.h()).json()["items"]), 1)

    def test_app_sessions_stay_out_of_the_organization_list(self):
        self.client.post(
            APP, json={"provider": "codex", "title": "x"}, headers=self.h()
        )

        self.assertEqual(self.client.get(BASE, headers=self.h()).json()["total"], 0)


class VisibilityTest(OrganizationSessionsCase):
    def test_a_member_sees_only_their_own(self):
        mine = self.open()
        theirs = self.open(title="Someone else's")
        self.hand_to_someone_else(theirs["id"])
        self.as_role("developer")

        listed = self.client.get(BASE, headers=self.h()).json()
        self.assertEqual([i["id"] for i in listed["items"]], [mine["id"]])
        self.assertEqual(
            self.client.get(f"{BASE}/{theirs['id']}", headers=self.h()).status_code, 404
        )
        self.assertEqual(
            self.client.post(
                f"{BASE}/{theirs['id']}/close",
                json={"status": "done"},
                headers=self.h(),
            ).status_code,
            404,
        )

    def test_an_admin_sees_and_closes_everyones(self):
        theirs = self.open()
        self.hand_to_someone_else(theirs["id"])
        self.as_role("admin")

        self.assertEqual(self.client.get(BASE, headers=self.h()).json()["total"], 1)
        closed = self.client.post(
            f"{BASE}/{theirs['id']}/close", json={"status": "done"}, headers=self.h()
        )
        self.assertEqual(closed.status_code, 200, closed.text)


class IsolationTest(OrganizationSessionsCase):
    def test_another_organization_never_sees_them(self):
        made = self.open()
        bob = self.outsider()

        self.assertEqual(self.client.get(BASE, headers=self.h(bob)).json()["total"], 0)
        self.assertEqual(
            self.client.get(f"{BASE}/{made['id']}", headers=self.h(bob)).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                f"{BASE}/{made['id']}/close",
                json={"status": "done"},
                headers=self.h(bob),
            ).status_code,
            404,
        )

    def test_the_same_person_in_another_organization_sees_only_that_one(self):
        made = self.open()
        self.outsider()
        from sqlalchemy import select

        from app.core.db.models import Organization

        with self.app.state.db.session() as s:
            beta = s.scalar(select(Organization.id).where(Organization.slug == "beta"))

        in_beta = {**self.h(), "X-Organization": beta}

        self.assertEqual(self.client.get(BASE, headers=in_beta).json()["total"], 0)
        self.assertEqual(
            self.client.get(f"{BASE}/{made['id']}", headers=in_beta).status_code, 404
        )

        there = self.open(headers=in_beta)
        in_acme = {**self.h(), "X-Organization": self.org["id"]}
        self.assertEqual(
            [i["id"] for i in self.client.get(BASE, headers=in_acme).json()["items"]],
            [made["id"]],
        )
        self.assertNotEqual(there["id"], made["id"])


class ExpiryTest(OrganizationSessionsCase):
    def test_an_idle_organization_session_closes_as_done(self):
        made = self.open()
        self.age(made["id"], 11)

        got = self.client.get(f"{BASE}/{made['id']}", headers=self.h()).json()

        self.assertEqual(got["status"], "done")
        self.assertEqual(
            got["summary"], "closed automatically after 10 minutes without activity"
        )
        self.assertIsNotNone(got["closed_at"])

    def test_an_idle_app_session_closes_on_list(self):
        made = self.client.post(
            APP, json={"provider": "codex", "title": "x"}, headers=self.h()
        ).json()
        fresh = self.client.post(
            APP, json={"provider": "codex", "title": "y"}, headers=self.h()
        ).json()
        self.age(made["id"], 11)
        self.age(fresh["id"], 9)

        rows = {
            r["id"]: r for r in self.client.get(APP, headers=self.h()).json()["items"]
        }

        self.assertEqual(rows[made["id"]]["status"], "done")
        self.assertEqual(rows[fresh["id"]]["status"], "running")

    def test_the_idle_close_leaves_a_note_on_the_timeline(self):
        made = self.open()
        self.age(made["id"], 11)

        got = self.client.get(f"{BASE}/{made['id']}/events", headers=self.h()).json()[
            "items"
        ]

        self.assertEqual(
            [(e["kind"], e["title"]) for e in got],
            [("note", "closed automatically after 10 minutes without activity")],
        )

    def test_recording_activity_keeps_a_session_open(self):
        made = self.open()
        self.age(made["id"], 9)
        self.client.post(
            f"{BASE}/{made['id']}/events",
            json={"kind": "note", "title": "still here"},
            headers=self.h(),
        )

        got = self.client.get(f"{BASE}/{made['id']}", headers=self.h()).json()

        self.assertEqual(got["status"], "running")

    def test_a_closed_session_is_not_touched(self):
        made = self.open()
        self.client.post(
            f"{BASE}/{made['id']}/close",
            json={"status": "failed", "summary": "broke"},
            headers=self.h(),
        )
        self.age(made["id"], 60)

        got = self.client.get(f"{BASE}/{made['id']}", headers=self.h()).json()

        self.assertEqual((got["status"], got["summary"]), ("failed", "broke"))

    def test_the_sweep_closes_idle_sessions_everywhere(self):
        from app.modules.agents import SessionsService

        made = self.open()
        self.age(made["id"], 30)

        with self.app.state.db.session() as s:
            self.assertEqual(SessionsService(s).expire(), 1)
