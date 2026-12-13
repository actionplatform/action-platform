"""A project or one app is archived and reactivated; the listing leaves archived ones out unless the filter asks for them."""

from __future__ import annotations

import unittest

from tests.test_access import GateCase, TestClient


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ProjectsArchiveTest(GateCase):
    def listed(self, archived: str = "") -> list[dict]:
        query = f"?archived={archived}" if archived else ""
        res = self.client.get(f"/api/v1/projects{query}", headers=self.h())
        self.assertEqual(res.status_code, 200, res.text)

        return res.json()

    def archive_project(self, archived: bool) -> dict:
        res = self.client.put(
            "/api/v1/projects/p1/archived",
            json={"archived": archived},
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 200, res.text)

        return res.json()

    def archive_app(self, archived: bool) -> dict:
        res = self.client.put(
            "/api/v1/projects/p1/apps/a1/archived",
            json={"archived": archived},
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 200, res.text)

        return res.json()

    def test_an_archived_project_leaves_the_default_listing(self):
        self.register()
        row = self.archive_project(True)

        self.assertIsNotNone(row["archived_at"])
        self.assertEqual(self.listed(), [])
        self.assertEqual([p["id"] for p in self.listed("only")], ["p1"])
        self.assertEqual([p["id"] for p in self.listed("include")], ["p1"])

    def test_a_reactivated_project_is_listed_again(self):
        self.register()
        self.archive_project(True)
        row = self.archive_project(False)

        self.assertIsNone(row["archived_at"])
        self.assertEqual([p["id"] for p in self.listed()], ["p1"])

    def test_an_archived_app_is_marked_and_filtered(self):
        self.register()
        app = self.archive_app(True)

        self.assertIsNotNone(app["archived_at"])
        self.assertEqual([a["id"] for p in self.listed() for a in p["apps"]], [])
        self.assertEqual(
            [a["id"] for p in self.listed("only") for a in p["apps"]], ["a1"]
        )

    def test_the_project_row_always_carries_the_flag(self):
        self.register()
        self.archive_app(True)

        res = self.client.get("/api/v1/projects/p1", headers=self.h())

        self.assertIsNotNone(res.json()["apps"][0]["archived_at"])

    def test_an_unknown_app_is_not_found(self):
        self.register()

        res = self.client.put(
            "/api/v1/projects/p1/apps/nope/archived",
            json={"archived": True},
            headers=self.h(),
        )

        self.assertEqual(res.status_code, 404)

    def test_the_history_stays(self):
        self.register()
        self.archive_app(True)
        self.archive_app(False)

        self.assertEqual([a["id"] for p in self.listed() for a in p["apps"]], ["a1"])
