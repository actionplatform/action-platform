"""CI runs with GitHub Actions run ids and long spans, and a push whose CI sync fails."""

from __future__ import annotations

import unittest
from unittest import mock

from sqlalchemy import BigInteger, inspect

from action_platform.core.context import Run
from app.core.db.models import CiRun
from app.repositories.ci.runs import CiRunStore
from app.services.jobs.handlers import JobHandlers
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

RUN_ID = 47_760_586_938
SPAN_MS = 3_000_000_000


@unittest.skipUnless(TestClient, "fastapi is not installed")
class CiRunBigintTest(GateCase):
    def test_columns_are_big_integers_after_migrations(self):
        db = self.app.state.db

        with db.session() as s:
            columns = {
                c["name"]: c["type"] for c in inspect(s.bind).get_columns("ci_run")
            }

        for name in ("number", "duration_ms"):
            self.assertIsInstance(columns[name], BigInteger, name)

    def test_run_id_and_long_span_are_stored(self):
        self.register()
        db = self.app.state.db

        with db.session() as s:
            CiRunStore(s).upsert(
                "a1",
                "github",
                [Run(number=RUN_ID, status="success", duration_ms=SPAN_MS)],
            )

        with db.session() as s:
            row = s.query(CiRun).filter_by(number=RUN_ID).one()

        self.assertEqual((row.number, row.duration_ms), (RUN_ID, SPAN_MS))

    def test_a_run_named_twice_in_one_sync_stays_one_row(self):
        self.register()
        db = self.app.state.db

        with db.session() as s:
            CiRunStore(s).upsert(
                "a1",
                "jenkins",
                [Run(number=7, status="running"), Run(number=7, status="success")],
                "build",
            )
            s.commit()

        with db.session() as s:
            CiRunStore(s).upsert(
                "a1", "jenkins", [Run(number=7, status="failure")], "build"
            )
            s.commit()

        with db.session() as s:
            rows = s.query(CiRun).filter_by(app_id="a1", number=7).all()

        self.assertEqual([r.status for r in rows], ["failure"])


class PushAfterSyncTest(unittest.TestCase):
    def handlers(self) -> JobHandlers:
        handlers = object.__new__(JobHandlers)
        handlers.registry = mock.Mock()
        handlers.configs = mock.Mock()
        handlers.context = mock.Mock(return_value=mock.Mock(registry_id="r1", body={}))

        return handlers

    def push(self, handlers: JobHandlers, sync) -> dict:
        with (
            mock.patch("app.services.jobs.handlers.PushService") as service,
            mock.patch("app.services.jobs.handlers.PushBranchRequest"),
            mock.patch.object(handlers, "import_activity", sync),
        ):
            service.return_value.push.return_value = {
                "branch": "feature/1",
                "sha": "abc",
            }

            return handlers.push({})

    def test_ci_sync_failure_keeps_the_push_result(self):
        sync = mock.Mock(side_effect=ValueError("integer out of range"))

        result = self.push(self.handlers(), sync)

        self.assertEqual(result["branch"], "feature/1")
        self.assertEqual(result["sha"], "abc")
        self.assertIn("integer out of range", result["warnings"][0])

    def test_partial_sync_errors_become_a_warning(self):
        sync = mock.Mock(return_value={"ci": "boom", "tags": None})

        result = self.push(self.handlers(), sync)

        self.assertIn("ci: boom", result["warnings"][0])

    def test_clean_sync_adds_no_warning(self):
        sync = mock.Mock(return_value={"ci": None})

        result = self.push(self.handlers(), sync)

        self.assertNotIn("warnings", result)
