"""The live stream as it follows new events, the sweep that announces machines going offline and the prune that keeps the tables small."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta

from action_platform.testing.fixtures import TempCase
from tests.support import migrated_url

ORG = "org-acme"
MOMENT = datetime(2026, 12, 16, 12, 0, 0)


class LiveDataCase(TempCase):
    def setUp(self):
        super().setUp()
        from app.core.db import Database
        from app.core.db.models import Organization, Project

        self.database = Database(migrated_url(self.tmp_path / "live.db"))

        with self.database.session() as s:
            s.add(Organization(id=ORG, name="Acme", slug="acme"))
            s.flush()
            s.add(
                Project(
                    id="p1",
                    organization_id=ORG,
                    name="Web",
                    slug="web",
                    team_id="t-web",
                )
            )

        self.share(True)

    def tearDown(self):
        self.database.dispose()
        super().tearDown()

    def share(self, enabled: bool) -> None:
        from app.modules.live.schemas import LiveSettings
        from app.modules.live.services import LiveSettingsService

        with self.database.session() as s:
            LiveSettingsService(s).put(
                ORG,
                "p1",
                "person-ana",
                LiveSettings(enabled=enabled, audience="team", detail="logs"),
            )

    def task(
        self, task_id: str, started: datetime, finished: datetime | None = None
    ) -> str:
        from app.modules.live.models import LiveLogLine, LiveTask, LiveTaskStage

        with self.database.session() as s:
            s.add(
                LiveTask(
                    id=f"key-{task_id}",
                    organization_id=ORG,
                    project_id="p1",
                    app_name="demo",
                    machine_id="m-1",
                    task_id=task_id,
                    title=task_id,
                    source_kind="manual",
                    status="done" if finished else "running",
                    person_id="person-ana",
                    started_at=started,
                    finished_at=finished,
                )
            )
            s.flush()
            s.add(
                LiveTaskStage(
                    task_id=f"key-{task_id}", stage="decide", status="done", at=started
                )
            )
            s.add(
                LiveLogLine(task_id=f"key-{task_id}", line_no=1, at=started, text="hi")
            )

        return f"key-{task_id}"

    def machine(self, seen: datetime, online: bool = True) -> None:
        from app.modules.live.models import LiveMachine

        with self.database.session() as s:
            s.add(
                LiveMachine(
                    id="lm-1",
                    organization_id=ORG,
                    person_id="person-ana",
                    machine_id="m-1",
                    name="acme-laptop",
                    os="darwin",
                    studio_version="1.150.0",
                    last_seen_at=seen,
                    last_seq=1,
                    running_tasks=0,
                    active_routines=0,
                    online=online,
                )
            )

    def event(self, type: str, project: str | None = "p1", **payload) -> int:
        from app.modules.live.models import LiveEvent

        with self.database.session() as s:
            row = LiveEvent(
                organization_id=ORG,
                project_id=project,
                person_id="person-ana",
                type=type,
                ref="key-T-1",
                payload=json.dumps(payload),
                at=MOMENT,
            )
            s.add(row)
            s.flush()

            return row.id


class FakeQueue:
    def __init__(self):
        self.next = []

    def enqueue_next(self, kind, after, priority):
        self.next.append((str(kind), after))


class PruneTest(LiveDataCase):
    def test_tasks_go_after_their_retention_and_events_after_ten_minutes(self):
        from app.modules.live.models import (
            LiveEvent,
            LiveLogLine,
            LiveTask,
            LiveTaskStage,
        )
        from app.modules.live.services import prune

        self.task(
            "old", MOMENT - timedelta(days=40), MOMENT - timedelta(days=30, seconds=1)
        )
        self.task(
            "kept", MOMENT - timedelta(days=40), MOMENT - timedelta(days=29, hours=23)
        )
        self.task("never-ended", MOMENT - timedelta(days=31))
        self.event("task.stage")

        with self.database.session() as s:
            s.query(LiveEvent).update({"at": MOMENT - timedelta(minutes=10, seconds=1)})

        fresh = self.event("task.stage")

        counts = prune(self.database, MOMENT)

        with self.database.session() as s:
            self.assertEqual([t.task_id for t in s.query(LiveTask)], ["kept"])
            self.assertEqual(s.query(LiveTaskStage).count(), 1)
            self.assertEqual(s.query(LiveLogLine).count(), 1)
            self.assertEqual([e.id for e in s.query(LiveEvent)], [fresh])

        self.assertEqual(counts["tasks"], 2)

    def test_the_organization_setting_tunes_the_retention(self):
        from app.core.db.models import OrganizationSetting
        from app.modules.live.models import LiveTask
        from app.modules.live.services import prune

        with self.database.session() as s:
            s.add(
                OrganizationSetting(
                    organization_id=ORG,
                    git_author_name="Acme",
                    git_author_email="ci@example.com",
                    live_retention_days=7,
                )
            )

        self.task("week", MOMENT - timedelta(days=9), MOMENT - timedelta(days=8))
        self.task("day", MOMENT - timedelta(days=2), MOMENT - timedelta(days=1))

        prune(self.database, MOMENT)

        with self.database.session() as s:
            self.assertEqual([t.task_id for t in s.query(LiveTask)], ["day"])

    def test_machines_unseen_for_90_days_are_forgotten(self):
        from app.modules.live.models import LiveMachine
        from app.modules.live.services import prune

        self.machine(MOMENT - timedelta(days=90, seconds=1), online=False)

        prune(self.database, MOMENT)

        with self.database.session() as s:
            self.assertEqual(s.query(LiveMachine).count(), 0)

    def test_the_prune_schedules_its_next_round(self):
        from app.modules.live.services import LivePrune

        queue = FakeQueue()
        LivePrune(self.database, queue).run(MOMENT)

        self.assertEqual(queue.next, [("live.prune", timedelta(hours=1))])


class SweepTest(LiveDataCase):
    def test_a_machine_quiet_for_90_seconds_goes_offline_once(self):
        from app.modules.live.models import LiveEvent, LiveMachine
        from app.modules.live.services import OfflineSweep

        self.machine(MOMENT - timedelta(seconds=89))
        queue = FakeQueue()

        self.assertEqual(OfflineSweep(self.database, queue).run(MOMENT), {"offline": 0})
        self.assertEqual(
            OfflineSweep(self.database, queue).run(MOMENT + timedelta(seconds=1)),
            {"offline": 1},
        )
        self.assertEqual(
            OfflineSweep(self.database, queue).run(MOMENT + timedelta(seconds=2)),
            {"offline": 0},
        )

        with self.database.session() as s:
            self.assertFalse(s.query(LiveMachine).one().online)
            self.assertEqual(
                [e.type for e in s.query(LiveEvent) if e.type.startswith("machine")],
                ["machine.offline"],
            )

        self.assertEqual(queue.next[0], ("live.sweep", timedelta(seconds=15)))


class StreamFollowTest(LiveDataCase):
    def viewer(self):
        from app.modules.live.services import Viewer

        return Viewer("person-bea", {ORG: "member"}, {"t-web": "developer"})

    def collect(self, watch, start, clock, push=()):
        from app.modules.live.services import LiveHub, LiveStream, TableSource

        async def run():
            hub = LiveHub(TableSource(self.database.session), poll=0.01)
            stream = LiveStream(self.database.session, hub, clock)
            frames = []

            async def never():
                return False

            async def feed():
                await asyncio.sleep(0.05)

                for action in push:
                    action()

            feeding = asyncio.create_task(feed())

            async for text in stream.frames(watch, start, True, never):
                frames.append(text)

            await feeding

            return frames

        return asyncio.run(run())

    def test_new_events_reach_the_viewer_and_a_ping_keeps_the_line_open(self):
        from app.modules.live.services import Clock, Watch

        start = self.event("task.created", task_key="key-T-1")

        frames = self.collect(
            Watch(self.viewer(), ORG),
            start,
            Clock(ping=0.0, open=0.3, tick=0.01),
            push=[lambda: self.event("task.stage", task_key="key-T-1", stage="decide")],
        )

        self.assertIn(": ping\n\n", frames)
        self.assertTrue(any("event: task.stage" in f for f in frames))

    def test_a_stream_on_a_project_ends_when_sharing_turns_off(self):
        from app.modules.live.services import Clock, Watch

        start = self.event("task.created", task_key="key-T-1")

        frames = self.collect(
            Watch(self.viewer(), ORG, {"p1"}),
            start,
            Clock(ping=60.0, open=30.0, tick=0.01),
            push=[lambda: self.share(False), lambda: self.event("task.stage")],
        )

        self.assertTrue(
            frames[-1].startswith("id: ") and "event: settings.changed" in frames[-1]
        )
        self.assertFalse(any("event: task.stage" in f for f in frames))

    def test_an_event_on_a_hidden_project_is_never_written(self):
        from app.core.db.models import Project
        from app.modules.live.services import Clock, Watch

        with self.database.session() as s:
            s.add(
                Project(
                    id="p2",
                    organization_id=ORG,
                    name="Ops",
                    slug="ops",
                    team_id="t-ops",
                )
            )

        start = self.event("task.created", task_key="key-T-1")

        frames = self.collect(
            Watch(self.viewer(), ORG),
            start,
            Clock(ping=60.0, open=0.3, tick=0.01),
            push=[lambda: self.event("task.created", project="p2", task_key="hidden")],
        )

        self.assertFalse(any("hidden" in f for f in frames))


class MigrationTest(TempCase):
    def test_the_live_migration_downgrades_and_upgrades_again(self):
        from alembic import command
        from sqlalchemy import inspect

        from app.core.db import Database

        db = Database(f"sqlite:///{self.tmp_path / 'migrate.db'}")
        db.migrate()

        def live_tables() -> set[str]:
            return {
                t for t in inspect(db.engine).get_table_names() if t.startswith("live_")
            }

        def columns() -> set[str]:
            return {
                c["name"]
                for c in inspect(db.engine).get_columns("organization_setting")
            }

        self.assertEqual(len(live_tables()), 9)
        command.downgrade(db.config(), "0088")
        self.assertEqual(live_tables(), set())
        self.assertNotIn("live_retention_days", columns())
        command.upgrade(db.config(), "head")
        self.assertEqual(len(live_tables()), 9)
        self.assertIn("live_retention_days", columns())
        db.dispose()
