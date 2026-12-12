from __future__ import annotations

import unittest

from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

BAD = ("a--b", "-ab", "ab-", "a---b")


@unittest.skipUnless(TestClient, "fastapi is not installed")
class SlugHyphenTest(GateCase):
    def create(self, slug: str):
        return self.client.post(
            "/api/auth/organizations",
            json={"name": "Beta", "slug": slug},
            headers=self.h(),
        )

    def rename(self, slug: str):
        return self.client.patch(
            "/api/v1/organization",
            json={"slug": slug},
            headers={**self.h(), "X-Organization": self.org["id"]},
        )

    def test_creating_an_organization_refuses_a_slug_with_stray_hyphens(self):
        for slug in BAD:
            with self.subTest(slug=slug):
                res = self.create(slug)

                self.assertEqual(res.status_code, 400, res.text)
                self.assertIn("hyphen", res.json()["detail"])

    def test_creating_an_organization_accepts_single_hyphens(self):
        self.assertEqual(self.create("beta-two").status_code, 201)

    def test_renaming_an_organization_refuses_a_slug_with_stray_hyphens(self):
        for slug in BAD:
            with self.subTest(slug=slug):
                self.assertEqual(self.rename(slug).status_code, 422)

        self.assertEqual(self.rename("acme-inc").status_code, 200)

    def test_adding_an_app_refuses_a_repository_name_with_stray_hyphens(self):
        self.register()

        for name in ("my--repo", "-repo", "repo-"):
            with self.subTest(name=name):
                res = self.client.post(
                    "/api/v1/projects/p1/apps",
                    json={"url": f"https://github.com/acme/{name}.git"},
                    headers=self.h(),
                )

                self.assertEqual(res.status_code, 400, res.text)
                self.assertIn("hyphen", res.json()["detail"])


@unittest.skipUnless(TestClient, "fastapi is not installed")
class SlugAuditTest(GateCase):
    def test_it_reports_what_is_already_stored_and_changes_nothing(self):
        from app.core.db.models import (
            App,
            Organization,
            OrganizationSlugAlias,
            Project,
        )
        from app.core.db.slug_audit import ambiguous_slugs

        with self.app.state.db.session() as s:
            s.add(Organization(id="o2", name="Odd", slug="od--d"))
            s.add(
                OrganizationSlugAlias(slug="old--one", organization_id=self.org["id"])
            )
            s.add(
                Project(id="p1", organization_id=self.org["id"], name="Web", slug="web")
            )
            s.add(App(id="a1", project_id="p1", registry_id="r1", name="my--app"))
            s.add(App(id="a2", project_id="p1", registry_id="r2", name="fine-app"))

        with self.app.state.db.session() as s:
            found = {(f.kind, f.value) for f in ambiguous_slugs(s)}

            self.assertEqual(
                found,
                {
                    ("organization", "od--d"),
                    ("retired organization slug", "old--one"),
                    ("app", "my--app"),
                },
            )
            self.assertEqual(s.get(Organization, "o2").slug, "od--d")
