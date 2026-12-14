"""Smoke test of agent sessions and the event stream, end to end on the test app: two organizations work at once, each opens a session and records an event, each stream carries its own and never the other's, and the library's client reads the same frames."""

from __future__ import annotations

import unittest
from unittest import mock

from tests.roles import RoleCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

STREAM = "/api/v1/events/stream"


def sessions_of(project: str, app: str) -> str:
    return f"/api/v1/projects/{project}/apps/{app}/agent-sessions"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class SessionsSmokeTest(RoleCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.as_role("owner")
        self.bob = self.outsider()

        from sqlalchemy import delete, select

        from app.core.db.models import App, Member, Organization, Project

        with self.app.state.db.session() as s:
            beta = s.scalar(select(Organization.id).where(Organization.slug == "beta"))
            s.execute(
                delete(Member).where(
                    Member.organization_id == beta, Member.user_id == self.user_id
                )
            )
            s.add(Project(id="pb", organization_id=beta, name="Ops", slug="ops"))
            s.add(App(id="ab", project_id="pb", registry_id="r-beta", name="ops"))

    def stream(self, token: str | None, **params) -> str:
        """The followed stream's text, open for one round."""
        headers = self.h(token)
        last = params.pop("last_event_id", None)

        if last is not None:
            headers["Last-Event-ID"] = str(last)

        with mock.patch("app.modules.events.api.stream.OPEN_SECONDS", -1):
            res = self.client.get(STREAM, params=params, headers=headers)

        assert res.status_code == 200, res.text

        return res.text

    def work(self, token: str, project: str, app: str) -> str:
        """Open a session, record a note on it; the session id."""
        opened = self.client.post(
            sessions_of(project, app),
            json={"provider": "codex", "title": f"Work on {app}"},
            headers=self.h(token),
        )
        assert opened.status_code == 201, opened.text
        session = opened.json()["id"]
        noted = self.client.post(
            f"{sessions_of(project, app)}/{session}/events",
            json={"kind": "note", "title": "Chose the smaller fix"},
            headers=self.h(token),
        )
        assert noted.status_code == 201, noted.text

        return session

    def events(self, text: str) -> list:
        from action_platform.remote.client import Remote

        remote = Remote("https://p.example", "t")

        with mock.patch.object(remote, "_stream", return_value=iter(text.splitlines())):
            return list(remote.events(0))

    def test_each_organization_receives_its_own_session_events_only(self):
        ana = self.work(self.session, "p1", "a1")
        bob = self.work(self.bob, "pb", "ab")

        mine = self.events(self.stream(self.session, after=0))
        theirs = self.events(self.stream(self.bob, after=0))

        self.assertEqual(
            [(e.kind, e.subject_id) for e in mine],
            [("session.created", ana), ("session.updated", ana)],
        )
        self.assertEqual(
            [(e.kind, e.subject_id) for e in theirs],
            [("session.created", bob), ("session.updated", bob)],
        )
        self.assertEqual({e.organization_id for e in mine}, {self.org["id"]})
        self.assertNotIn(self.org["id"], {e.organization_id for e in theirs})

    def test_a_stream_opened_before_the_work_receives_it_on_resume(self):
        self.work(self.session, "p1", "a1")
        cursor = self.events(self.stream(self.session, after=0))[-1].id

        later = self.work(self.session, "p1", "a1")
        self.work(self.bob, "pb", "ab")

        resumed = self.events(self.stream(self.session, last_event_id=cursor))

        self.assertEqual({e.subject_id for e in resumed}, {later})
        self.assertTrue(all(e.id > cursor for e in resumed))

    def test_another_organization_cannot_touch_a_session(self):
        session = self.work(self.session, "p1", "a1")
        base = sessions_of("p1", "a1")

        refused = (
            self.client.get(base, headers=self.h(self.bob)).status_code,
            self.client.post(
                base,
                json={"provider": "codex", "title": "Sneak in"},
                headers=self.h(self.bob),
            ).status_code,
            self.client.post(
                f"{base}/{session}/events",
                json={"kind": "note", "title": "Sneak in"},
                headers=self.h(self.bob),
            ).status_code,
        )

        self.assertEqual(refused, (404, 404, 404))

    def test_the_stream_and_sessions_refuse_an_unauthenticated_caller(self):
        for headers in ({}, {"Authorization": "Bearer not-a-token"}):
            with self.subTest(headers=headers):
                self.assertEqual(
                    self.client.get(
                        STREAM, params={"follow": "false"}, headers=headers
                    ).status_code,
                    401,
                )
                self.assertEqual(
                    self.client.post(
                        sessions_of("p1", "a1"),
                        json={"provider": "codex", "title": "Anonymous"},
                        headers=headers,
                    ).status_code,
                    401,
                )
