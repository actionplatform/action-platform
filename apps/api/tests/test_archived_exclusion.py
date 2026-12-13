"""An archived project or app leaves the insights, the management readings, security scans and counts, the scheduled sweeps and webhook-driven syncs."""

from __future__ import annotations

import unittest

from tests.test_access import GateCase, TestClient


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ArchivedExclusionTest(GateCase):
    def archive(self, path: str) -> None:
        res = self.client.put(path, json={"archived": True}, headers=self.h())
        self.assertEqual(res.status_code, 200, res.text)

    def archive_app(self) -> None:
        self.archive("/api/v1/projects/p1/apps/a1/archived")

    def archive_project(self) -> None:
        self.archive("/api/v1/projects/p1/archived")

    def test_the_sync_sweep_skips_an_archived_app(self):
        from app.services.jobs import JobQueue
        from app.services.projects.sync_sweep import SyncSweep

        self.register()
        self.archive_app()
        db = self.app.state.db

        self.assertEqual(SyncSweep(db, JobQueue(db)).run(), {"apps": 0, "deferred": 0})

    def test_the_security_sweep_skips_an_archived_project(self):
        from app.services.jobs import JobQueue
        from app.services.security.sweep import SecuritySweep

        self.register()
        self.archive_project()
        db = self.app.state.db

        self.assertEqual(SecuritySweep(db, JobQueue(db)).run(), {"apps": 0})

    def test_the_protection_sweep_reads_no_archived_app(self):
        from app.repositories.protection import ProtectionStore

        self.register()
        self.archive_app()

        with self.app.state.db.session() as s:
            self.assertEqual(ProtectionStore(s).apps(), [])

    def test_a_scan_queues_nothing_for_an_archived_app(self):
        self.register()
        self.archive_app()

        res = self.client.post("/api/v1/projects/p1/security/scan", headers=self.h())

        self.assertEqual(res.status_code, 202, res.text)
        self.assertEqual(res.json()["jobs"], [])

    def test_the_security_matrix_leaves_an_archived_app_out(self):
        self.register()
        self.archive_app()

        res = self.client.get("/api/v1/projects/p1/security/apps", headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["items"], [])

    def test_insights_count_no_archived_app(self):
        from app.core.db.models import Project
        from app.repositories.insights import Insights

        self.register()
        self.archive_app()

        with self.app.state.db.session() as s:
            org = s.get(Project, "p1").organization_id

            self.assertEqual(Insights(s).dashboard(org)["apps"], 0)

    def test_management_reads_no_archived_app(self):
        from app.repositories.management import ManagementReads

        self.register()
        self.archive_project()

        with self.app.state.db.session() as s:
            self.assertEqual(ManagementReads(s).apps(["p1"]), [])

    def test_a_reactivated_app_counts_again(self):
        from app.repositories.management import ManagementReads

        self.register()
        self.archive_app()
        self.client.put(
            "/api/v1/projects/p1/apps/a1/archived",
            json={"archived": False},
            headers=self.h(),
        )

        with self.app.state.db.session() as s:
            self.assertEqual(len(ManagementReads(s).apps(["p1"])), 1)
