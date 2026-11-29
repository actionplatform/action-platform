"""The scheduled sync: due apps get a sync job, sooner the more recently they changed."""

from __future__ import annotations

import json
import unittest
from datetime import datetime, timedelta

from app.services.jobs.kinds import Kind
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


class IntervalTest(unittest.TestCase):
    def test_recent_changes_sync_sooner(self):
        from app.services.projects.sync_sweep import interval

        at = datetime(2026, 11, 28, 12)

        self.assertEqual(interval(at - timedelta(minutes=5), at), timedelta(minutes=2))
        self.assertEqual(interval(at - timedelta(hours=5), at), timedelta(minutes=10))
        self.assertEqual(interval(at - timedelta(days=3), at), timedelta(hours=1))
        self.assertEqual(interval(at - timedelta(days=30), at), timedelta(hours=6))
        self.assertEqual(interval(None, at), timedelta(hours=1))


@unittest.skipUnless(TestClient, "fastapi is not installed")
class SyncSweepTest(GateCase):
    def sweep(self):
        from app.services.jobs import JobQueue
        from app.services.projects.sync_sweep import SyncSweep

        db = self.app.state.db

        return SyncSweep(db, JobQueue(db))

    def test_a_due_app_gets_one_sync_and_waits_its_turn(self):
        from sqlalchemy import select

        from app.core.db.models import App, Job
        from app.core.shared.clock import now

        self.register()

        self.assertEqual(self.sweep().run(), {"apps": 1, "deferred": 0})
        self.assertEqual(self.sweep().run(), {"apps": 0, "deferred": 0})

        with self.app.state.db.session() as s:
            jobs = s.scalars(select(Job).where(Job.kind == Kind.SYNC)).all()
            app = s.get(App, "a1")

            self.assertEqual(len(jobs), 1)
            self.assertTrue(json.loads(jobs[0].payload)["scheduled"])
            self.assertEqual(jobs[0].priority, 0)
            self.assertGreater(app.next_sync_at, now() + timedelta(minutes=55))
            self.assertEqual(
                len(
                    s.scalars(
                        select(Job).where(
                            Job.kind == Kind.SYNC_SWEEP, Job.status == "queued"
                        )
                    ).all()
                ),
                1,
            )

    def test_a_change_makes_the_app_hot(self):
        from app.core.db.models import App

        self.register()
        self.sweep().changed("a1")

        with self.app.state.db.session() as s:
            app = s.get(App, "a1")

            self.assertIsNotNone(app.last_change_at)
            self.assertLessEqual(
                app.next_sync_at - app.last_change_at, timedelta(minutes=2)
            )

    def test_a_scheduled_sync_with_no_moved_ref_imports_nothing(self):
        from unittest import mock

        from app.repositories.workspace.source import get_registry
        from app.services.jobs.handlers import JobHandlers
        from app.services.projects.sync_sweep import sync_payload

        registry_id = self.register()
        payload = sync_payload(self.org["id"], "a1", registry_id)

        with (
            mock.patch(
                "app.services.projects.apps.service.AppService.sync", return_value={}
            ),
            mock.patch.object(JobHandlers, "_digest", return_value="same"),
            mock.patch.object(JobHandlers, "import_activity") as imported,
        ):
            JobHandlers(self.app.state.db, self.app.state.sealer, get_registry()).sync(
                payload
            )

        self.assertFalse(imported.called)

    def test_a_webhook_connected_app_is_only_swept_as_a_safety_net(self):
        from app.core.db.models import App
        from app.core.shared.clock import now
        from app.services.projects.sync_sweep import SAFETY_NET

        self.register()
        self.sweep().changed("a1")

        with self.app.state.db.session() as s:
            s.get(App, "a1").last_webhook_at = now() - timedelta(hours=1)
            s.get(App, "a1").next_sync_at = now() - timedelta(minutes=1)

        self.assertEqual(self.sweep().run()["apps"], 1)

        with self.app.state.db.session() as s:
            self.assertGreaterEqual(
                s.get(App, "a1").next_sync_at - now(), SAFETY_NET - timedelta(minutes=1)
            )

        self.sweep().changed("a1")

        with self.app.state.db.session() as s:
            self.assertGreaterEqual(
                s.get(App, "a1").next_sync_at - now(), SAFETY_NET - timedelta(minutes=1)
            )

    def test_a_host_out_of_quota_defers_its_apps_until_the_reset(self):
        from sqlalchemy import select

        from app.core.db.models import App, HostBudget, Job
        from app.core.shared.clock import now
        from app.repositories.integrations import host_key_of

        self.register()
        reset = now() + timedelta(minutes=40)

        with self.app.state.db.session() as s:
            app = s.get(App, "a1")
            key = host_key_of(self.org["id"], app.source_host_id)
            s.add(HostBudget(host_key=key, remaining=3, quota=5000, reset_at=reset))

        self.assertEqual(self.sweep().run(), {"apps": 0, "deferred": 1})

        with self.app.state.db.session() as s:
            self.assertGreaterEqual(s.get(App, "a1").next_sync_at, reset)
            self.assertEqual(
                s.scalars(select(Job).where(Job.kind == Kind.SYNC)).all(), []
            )

    def test_a_rate_limited_sync_backs_off_instead_of_failing(self):
        from unittest import mock

        from action_platform.core import rest
        from app.core.db.models import App
        from app.core.shared.clock import now
        from app.repositories.workspace.source import get_registry
        from app.services.jobs.handlers import JobHandlers
        from app.services.projects.sync_sweep import sync_payload

        registry_id = self.register()
        reset = now() + timedelta(minutes=30)
        payload = sync_payload(self.org["id"], "a1", registry_id)

        with mock.patch(
            "app.services.projects.apps.service.AppService.sync",
            side_effect=rest.RateLimited("API rate limit exceeded", reset),
        ):
            result = JobHandlers(
                self.app.state.db, self.app.state.sealer, get_registry()
            ).sync(payload)

        self.assertEqual(result["rate_limited_until"], reset.isoformat())

        with self.app.state.db.session() as s:
            self.assertGreaterEqual(s.get(App, "a1").next_sync_at, reset)


class HostBudgetStoreTest(GateCase):
    def test_validators_round_trip_per_app_and_endpoint(self):
        from action_platform.core.rest import Cached
        from app.repositories.integrations import ResponseStore

        self.register()
        store = ResponseStore(self.app.state.db, "a1")

        self.assertIsNone(store.load("https://api.github.com/repos/a/b/commits"))
        store.store(
            "https://api.github.com/repos/a/b/commits",
            Cached('"e1"', None, [{"sha": "x"}]),
        )
        store.store(
            "https://api.github.com/repos/a/b/commits",
            Cached('"e2"', None, [{"sha": "y"}]),
        )

        found = store.load("https://api.github.com/repos/a/b/commits")
        self.assertEqual((found.etag, found.body), ('"e2"', [{"sha": "y"}]))
        self.assertIsNone(store.load("https://api.github.com/repos/a/b/tags"))

    def test_the_meter_writes_the_freshest_quota_once(self):
        from datetime import timedelta

        from action_platform.core.rest import Limit
        from app.core.shared.clock import now
        from app.repositories.integrations import QuotaMeter, blocked_until

        db = self.app.state.db
        meter = QuotaMeter(db, "h1")
        reset = now() + timedelta(minutes=10)
        meter.observe(Limit(900, 5000, reset))
        meter.observe(Limit(20, 5000, reset))
        meter.flush()

        self.assertEqual(blocked_until(db, "h1", now()), reset)
        self.assertIsNone(blocked_until(db, "h1", reset + timedelta(seconds=1)))
        self.assertIsNone(blocked_until(db, "other", now()))

        meter.observe(Limit(4000, 5000, reset))
        meter.flush()

        self.assertIsNone(blocked_until(db, "h1", now()))

    def test_a_row_inserted_meanwhile_is_updated(self):
        from unittest.mock import patch

        from sqlalchemy.orm import Session

        from action_platform.core.rest import Cached
        from app.repositories.integrations import ResponseStore

        self.register()
        store = ResponseStore(self.app.state.db, "a1")
        store.store("https://api.github.com/x", Cached('"a"', None, {"v": 1}))
        get = Session.get
        calls = []

        def stale(self, model, key, *args, **kwargs):
            calls.append(key)
            return None if len(calls) == 1 else get(self, model, key, *args, **kwargs)

        with patch.object(Session, "get", stale):
            store.store("https://api.github.com/x", Cached('"b"', None, {"v": 2}))

        loaded = store.load("https://api.github.com/x")
        self.assertEqual((loaded.etag, loaded.body), ('"b"', {"v": 2}))
