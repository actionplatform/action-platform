"""Who sees a project's agent sessions: the setting, and its effect on the list, a session, its timeline and the activity."""

from __future__ import annotations

import unittest

from tests.roles import MANAGERS, ROLES, RoleCase
from tests.test_agent_sessions import BASE, SESSION

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

SETTINGS = "/api/v1/projects/p1/agent-sessions/settings"
ACTIVITY = "/api/v1/projects/p1/apps/a1/activity"
READERS = ("developer", "viewer")


@unittest.skipUnless(TestClient, "fastapi is not installed")
class VisibilityCase(RoleCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.as_role("owner")
        self.mine = self.open()
        self.theirs = self.open(title="Someone else's run")
        self.hand_to_someone_else(self.theirs["id"])
        self.note(self.mine["id"], "mine")
        self.note(self.theirs["id"], "theirs")

    def open(self, **body) -> dict:
        res = self.client.post(BASE, json={**SESSION, **body}, headers=self.h())
        assert res.status_code == 201, res.text

        return res.json()

    def note(self, session_id: str, title: str) -> None:
        res = self.client.post(
            f"{BASE}/{session_id}/events",
            json={"kind": "note", "title": title},
            headers=self.h(),
        )
        assert res.status_code == 201, res.text

    def hand_to_someone_else(self, session_id: str) -> None:
        from app.modules.agents.models import AgentSession

        with self.app.state.db.session() as s:
            s.get(AgentSession, session_id).actor_id = "someone-else"

    def choose(self, visibility: str) -> None:
        self.as_role("owner")
        res = self.client.put(
            SETTINGS, json={"visibility": visibility}, headers=self.h()
        )
        assert res.status_code == 200, res.text

    def listed(self) -> list[str]:
        res = self.client.get(BASE, headers=self.h())
        assert res.status_code == 200, res.text

        return [row["id"] for row in res.json()["items"]]


class SettingsTest(VisibilityCase):
    def test_a_project_that_never_set_it_shows_sessions_to_the_project(self):
        res = self.client.get(SETTINGS, headers=self.h())

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"visibility": "project"})

    def test_the_setting_is_kept_and_changed(self):
        self.choose("owner")
        self.assertEqual(
            self.client.get(SETTINGS, headers=self.h()).json(), {"visibility": "owner"}
        )

        self.choose("maintainers")
        self.assertEqual(
            self.client.get(SETTINGS, headers=self.h()).json(),
            {"visibility": "maintainers"},
        )

    def test_an_unknown_visibility_is_refused(self):
        res = self.client.put(SETTINGS, json={"visibility": "nobody"}, headers=self.h())

        self.assertEqual(res.status_code, 422)

    def test_every_role_reads_it_and_only_maintainers_change_it(self):
        for role in ROLES:
            self.as_role(role)

            with self.subTest(role=role):
                read = self.client.get(SETTINGS, headers=self.h())
                put = self.client.put(
                    SETTINGS, json={"visibility": "project"}, headers=self.h()
                )

                self.assertEqual(read.status_code, self.expected(role, ROLES[:-1]))
                self.assertEqual(put.status_code, self.expected(role, MANAGERS))

    def test_a_change_is_in_the_audit_trail(self):
        from app.core.db.models import AuditEvent

        self.choose("owner")

        with self.app.state.db.session() as s:
            [event] = (
                s.query(AuditEvent)
                .filter(AuditEvent.kind == "agent.settings_changed")
                .all()
            )

        self.assertEqual(event.actor_id, self.user_id)


class EnforcementTest(VisibilityCase):
    def test_the_project_shows_every_session_to_everyone_who_sees_it(self):
        for role in ROLES[:-1]:
            self.as_role(role)

            with self.subTest(role=role):
                self.assertCountEqual(
                    self.listed(), [self.mine["id"], self.theirs["id"]]
                )

    def test_maintainers_hide_every_session_from_the_rest(self):
        self.choose("maintainers")

        for role in ROLES[:-1]:
            self.as_role(role)
            wanted = [self.mine["id"], self.theirs["id"]] if role in MANAGERS else []

            with self.subTest(role=role):
                self.assertCountEqual(self.listed(), wanted)

                for row in (self.mine, self.theirs):
                    got = self.client.get(f"{BASE}/{row['id']}", headers=self.h())
                    events = self.client.get(
                        f"{BASE}/{row['id']}/events", headers=self.h()
                    )

                    self.assertEqual(got.status_code, 200 if wanted else 404)
                    self.assertEqual(events.status_code, 200 if wanted else 404)

    def test_owner_shows_a_person_their_own_sessions_and_maintainers_all(self):
        self.choose("owner")

        for role in ROLES[:-1]:
            self.as_role(role)
            everything = role in MANAGERS

            with self.subTest(role=role):
                self.assertCountEqual(
                    self.listed(),
                    [self.mine["id"], self.theirs["id"]]
                    if everything
                    else [self.mine["id"]],
                )
                own = self.client.get(f"{BASE}/{self.mine['id']}", headers=self.h())
                other = self.client.get(f"{BASE}/{self.theirs['id']}", headers=self.h())
                other_events = self.client.get(
                    f"{BASE}/{self.theirs['id']}/events", headers=self.h()
                )

                self.assertEqual(own.status_code, 200)
                self.assertEqual(other.status_code, 200 if everything else 404)
                self.assertEqual(other_events.status_code, 200 if everything else 404)

    def test_the_actor_filter_cannot_widen_what_owner_shows(self):
        self.choose("owner")
        self.as_role("developer")
        res = self.client.get(BASE, params={"actor": "someone-else"}, headers=self.h())

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["items"], [])

    def test_the_activity_follows_the_setting(self):
        def titles() -> str:
            res = self.client.get(
                ACTIVITY, params={"kind": "session"}, headers=self.h()
            )
            assert res.status_code == 200, res.text

            return " ".join(e["title"] for e in res.json()["events"])

        self.choose("owner")
        self.as_role("developer")
        self.assertIn("mine", titles())
        self.assertNotIn("theirs", titles())

        self.choose("maintainers")
        self.as_role("developer")
        self.assertEqual(titles(), "")

        self.as_role("maintainer")
        self.assertIn("theirs", titles())

    def test_the_setting_of_one_project_does_not_reach_another(self):
        from app.modules.agents.services import AgentSettingsService

        self.choose("maintainers")

        with self.app.state.db.session() as s:
            lens = AgentSettingsService(s)

            self.assertEqual(lens.get("p1").visibility, "maintainers")
            self.assertEqual(lens.get("other").visibility, "project")


class LensTest(unittest.TestCase):
    def test_who_sees_whose(self):
        from app.modules.agents.services import Lens

        cases = [
            ("project", False, "x", True),
            ("maintainers", False, "me", False),
            ("maintainers", True, "x", True),
            ("owner", False, "me", True),
            ("owner", False, "x", False),
            ("owner", False, None, False),
            ("owner", True, "x", True),
        ]

        for visibility, maintainer, actor, wanted in cases:
            with self.subTest(
                visibility=visibility, maintainer=maintainer, actor=actor
            ):
                self.assertIs(Lens(visibility, "me", maintainer).sees(actor), wanted)
