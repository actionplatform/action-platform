"""The agent sessions sweep: running sessions idle for ten minutes close as done, every minute, and nothing else changes."""

from __future__ import annotations

from datetime import timedelta

from action_platform.testing.fixtures import TempCase
from tests.support import migrated_url

ORG = "org-acme"


class FakeQueue:
    def __init__(self):
        self.next = []

    def enqueue_next(self, kind, after, priority):
        self.next.append((str(kind), after))


class SweepCase(TempCase):
    def setUp(self):
        super().setUp()
        from app.core.db import Database
        from app.core.db.models import Organization

        self.database = Database(migrated_url(self.tmp_path / "sessions.db"))

        with self.database.session() as s:
            s.add(Organization(id=ORG, name="Acme", slug="acme"))

    def tearDown(self):
        self.database.dispose()
        super().tearDown()

    def session(self, session_id: str, status: str, minutes: float) -> None:
        from app.core.shared.clock import now
        from app.modules.agents.models import AgentSession

        moment = now() - timedelta(minutes=minutes)

        with self.database.session() as s:
            s.add(
                AgentSession(
                    id=session_id,
                    organization_id=ORG,
                    provider="codex",
                    title=session_id,
                    status=status,
                    created_at=moment,
                    updated_at=moment,
                )
            )

    def states(self) -> dict[str, tuple[str, str | None]]:
        from app.modules.agents.models import AgentSession

        with self.database.session() as s:
            return {r.id: (r.status, r.summary) for r in s.query(AgentSession)}


class IdleRuleTest(SweepCase):
    def test_the_idle_window_is_ten_minutes(self):
        from app.modules.agents.services.sessions import IDLE

        self.assertEqual(IDLE, timedelta(minutes=10))

    def test_a_running_session_idle_past_the_window_closes_as_done(self):
        from app.modules.agents.services.sessions import EXPIRED, SessionsService

        self.session("old", "running", 11)
        self.session("fresh", "running", 9)

        with self.database.session() as s:
            self.assertEqual(SessionsService(s).expire(), 1)

        self.assertEqual(
            self.states(), {"old": ("done", EXPIRED), "fresh": ("running", None)}
        )

    def test_the_close_sets_the_time_and_leaves_a_note(self):
        from app.modules.agents.models import AgentSession, AgentSessionEvent
        from app.modules.agents.services.sessions import EXPIRED, SessionsService

        self.session("old", "running", 11)

        with self.database.session() as s:
            SessionsService(s).expire()

        with self.database.session() as s:
            self.assertIsNotNone(s.get(AgentSession, "old").closed_at)
            events = s.query(AgentSessionEvent).all()
            self.assertEqual([(e.kind, e.title) for e in events], [("note", EXPIRED)])

    def test_a_session_already_closed_or_waiting_is_untouched(self):
        from app.modules.agents.services.sessions import SessionsService

        for name in ("done", "cancelled", "failed", "waiting"):
            self.session(name, name, 120)

        with self.database.session() as s:
            self.assertEqual(SessionsService(s).expire(), 0)

        self.assertEqual(
            self.states(),
            {n: (n, None) for n in ("done", "cancelled", "failed", "waiting")},
        )

    def test_recording_activity_refreshes_the_last_activity(self):
        from app.modules.agents.models import AgentSession
        from app.modules.agents.services.sessions import SessionsService

        self.session("busy", "running", 9.5)

        with self.database.session() as s:
            service = SessionsService(s)
            service.record(s.get(AgentSession, "busy"), "note", "working", None)

        from app.core.shared.clock import now

        with self.database.session() as s:
            row = s.get(AgentSession, "busy")
            self.assertGreater(row.updated_at, now() - timedelta(minutes=1))
            self.assertEqual(SessionsService(s).expire(), 0)


class SweepTest(SweepCase):
    def test_the_sweep_closes_idle_sessions_and_schedules_itself_every_minute(self):
        from app.modules.agents.services import SessionSweep

        self.session("old", "running", 30)
        queue = FakeQueue()

        done = SessionSweep(self.database, queue).run()

        self.assertEqual(done, {"expired": 1})
        self.assertEqual(self.states()["old"][0], "done")
        self.assertEqual(queue.next, [("agents.sweep", timedelta(minutes=1))])

    def test_the_sweep_has_a_job_handler(self):
        from app.services.jobs import handlers  # noqa: F401
        from app.services.jobs.registry import kinds

        self.assertIn("agents.sweep", [str(k) for k in kinds()])
