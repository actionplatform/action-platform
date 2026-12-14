"""The projects listing carries each app's clone URL and default branch, never a credential."""

from __future__ import annotations

import unittest

from tests.test_access import GateCase, TestClient


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ProjectsSourceTest(GateCase):
    def store(self, registry_id: str, url: str, default_branch: str) -> None:
        from app.core.db.models import RegistryEntry

        with self.app.state.db.session() as s:
            entry = s.get(RegistryEntry, registry_id)
            entry.url = url
            entry.default_branch = default_branch

    def listed(self) -> list[dict]:
        res = self.client.get("/api/v1/projects", headers=self.h())
        self.assertEqual(res.status_code, 200, res.text)

        return [a for p in res.json() for a in p["apps"]]

    def test_the_listing_carries_the_url_and_default_branch(self):
        registry_id = self.register()
        self.store(registry_id, "https://github.com/acme/demo.git", "develop")

        app = self.listed()[0]

        self.assertEqual(app["url"], "https://github.com/acme/demo.git")
        self.assertEqual(app["default_branch"], "develop")

    def test_a_registered_app_lists_the_url_it_was_registered_with(self):
        self.register()

        self.assertEqual(self.listed()[0]["url"], self.url)

    def test_a_url_stored_with_credentials_is_sanitized(self):
        registry_id = self.register()
        self.store(
            registry_id,
            "https://x-access-token:s3cr3t-token@github.com/acme/demo.git",
            "main",
        )

        res = self.client.get("/api/v1/projects", headers=self.h())

        self.assertEqual(self.listed()[0]["url"], "https://github.com/acme/demo.git")
        self.assertNotIn("s3cr3t-token", res.text)
        self.assertNotIn("x-access-token", res.text)

    def test_an_app_without_a_stored_source_leaves_the_fields_empty(self):
        self.register()
        self.store(self.listed()[0]["registry_id"], "", "")

        app = self.listed()[0]

        self.assertIsNone(app["url"])
        self.assertIsNone(app["default_branch"])
