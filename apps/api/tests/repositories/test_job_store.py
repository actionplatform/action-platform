from __future__ import annotations

from action_platform.testing.fixtures import TempCase
from tests.support import migrated_url


class AnyLiveTest(TempCase):
    def setUp(self) -> None:
        super().setUp()
        from app.core.db import Database
        from app.core.db.models import Job

        self.database = Database(migrated_url(self.tmp_path / "jobs.db"))
        self.addCleanup(self.database.dispose)

        with self.database.session() as s:
            for id, kind, app_id, status in (
                ("j1", "security_scan", "a1", "queued"),
                ("j2", "security_scan", "a2", "done"),
                ("j3", "sync", "a3", "running"),
                ("j4", "security_scan", "a4", "running"),
            ):
                s.add(
                    Job(id=id, kind=kind, app_id=app_id, dedupe_key=id, status=status)
                )

    def any_live(self, kind: str, app_ids: list[str]) -> bool:
        from app.repositories.jobs import JobStore

        with self.database.session() as s:
            return JobStore(s).any_live(kind, app_ids)

    def test_queued_or_running_job_of_the_kind_is_live(self) -> None:
        self.assertTrue(self.any_live("security_scan", ["a1"]))
        self.assertTrue(self.any_live("security_scan", ["a2", "a4"]))

    def test_finished_job_is_not_live(self) -> None:
        self.assertFalse(self.any_live("security_scan", ["a2"]))

    def test_job_of_another_kind_is_not_live(self) -> None:
        self.assertFalse(self.any_live("security_scan", ["a3"]))

    def test_no_apps_is_not_live(self) -> None:
        self.assertFalse(self.any_live("security_scan", []))
