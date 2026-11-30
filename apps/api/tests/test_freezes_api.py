"""The freeze routes and the organization's time zone: who reads, who creates, changes and deletes a freeze organization-wide (org.manage) or for a project (project.manage there), and what a window must be."""

from __future__ import annotations

import unittest

from tests.roles import MANAGERS, ROLES, RoleCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

ADMINS = ("owner", "admin")
WEEKEND = {
    "name": "Weekend",
    "starts_at": "2026-11-27T18:00",
    "ends_at": "2026-11-30T08:00",
    "repeat": "weekly",
}


@unittest.skipUnless(TestClient, "fastapi is not installed")
class FreezesCase(RoleCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import App, Project

        self.register()

        with self.app.state.db.session() as s:
            s.add(
                Project(
                    id="p2", organization_id=self.org["id"], name="Other", slug="other"
                )
            )
            s.flush()
            s.add(App(id="a2", project_id="p2", registry_id="r2", name="other"))

        self.as_role("owner")

    def create(self, **body):
        return self.client.post(
            "/api/v1/freezes", json={**WEEKEND, **body}, headers=self.h()
        )

    def seeded(self, **body) -> str:
        role = self.current
        self.as_role("owner")
        res = self.create(**body)
        assert res.status_code == 201, res.text
        self.as_role(role)

        return res.json()["id"]

    def as_role(self, role: str) -> None:
        self.current = role
        super().as_role(role)

    def listed(self) -> list[str]:
        res = self.client.get("/api/v1/freezes", headers=self.h())
        assert res.status_code == 200, res.text

        return [f["name"] for f in res.json()["items"]]


class ReadTest(FreezesCase):
    def test_every_member_reads_the_organization_freezes_and_those_of_projects_they_reach(
        self,
    ):
        self.as_role("owner")
        self.seeded(name="Org-wide")
        self.seeded(name="Web", project_id="p1")
        self.seeded(name="Other", project_id="p2")

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                expected = {"Org-wide"}

                if role != "teamless":
                    expected.add("Web")

                if role in ADMINS:
                    expected.add("Other")

                self.assertEqual(set(self.listed()), expected)

    def test_can_edit_and_where_one_may_be_added_follow_the_role(self):
        self.as_role("owner")
        self.seeded(name="Org-wide")
        self.seeded(name="Web", project_id="p1")

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                body = self.client.get("/api/v1/freezes", headers=self.h()).json()
                edit = {f["name"]: f["can_edit"] for f in body["items"]}

                self.assertEqual(edit["Org-wide"], role in ADMINS)
                self.assertEqual(body["can_create_organization"], role in ADMINS)

                if role != "teamless":
                    self.assertEqual(edit["Web"], role in MANAGERS)

                self.assertEqual("p1" in body["manageable_projects"], role in MANAGERS)
                self.assertEqual(body["timezone"], "UTC")


class WriteTest(FreezesCase):
    def test_an_organization_freeze_takes_org_manage(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.create(name=f"org {role}")

                self.assertEqual(
                    res.status_code, 201 if role in ADMINS else 403, res.text
                )

    def test_a_project_freeze_takes_project_manage_there(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.create(name=f"web {role}", project_id="p1")

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS, 201), res.text
                )

    def test_switching_a_project_freeze_off_takes_project_manage(self):
        self.as_role("owner")
        freeze = self.seeded(project_id="p1")

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.client.patch(
                    f"/api/v1/freezes/{freeze}",
                    json={"enabled": False},
                    headers=self.h(),
                )

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS, 200), res.text
                )

                if res.status_code == 200:
                    self.assertFalse(res.json()["enabled"])

    def test_changing_an_organization_freeze_takes_org_manage(self):
        self.as_role("owner")
        freeze = self.seeded()

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.client.patch(
                    f"/api/v1/freezes/{freeze}",
                    json={"name": "Renamed"},
                    headers=self.h(),
                )

                self.assertEqual(res.status_code, 200 if role in ADMINS else 403)

    def test_deleting_follows_the_same_rules(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                project = self.seeded(project_id="p1")
                organization = self.seeded()

                self.assertEqual(
                    self.client.delete(
                        f"/api/v1/freezes/{project}", headers=self.h()
                    ).status_code,
                    self.expected(role, MANAGERS, 204),
                )
                self.assertEqual(
                    self.client.delete(
                        f"/api/v1/freezes/{organization}", headers=self.h()
                    ).status_code,
                    204 if role in ADMINS else 403,
                )

    def test_a_freeze_of_a_project_not_reached_does_not_exist(self):
        self.as_role("owner")
        freeze = self.seeded(project_id="p2")
        self.as_role("maintainer")

        for res in (
            self.client.patch(
                f"/api/v1/freezes/{freeze}", json={"enabled": False}, headers=self.h()
            ),
            self.client.delete(f"/api/v1/freezes/{freeze}", headers=self.h()),
            self.create(project_id="p2"),
        ):
            self.assertEqual(res.status_code, 404, res.text)

        self.assertEqual(
            self.client.delete("/api/v1/freezes/nope", headers=self.h()).status_code,
            404,
        )


class WindowTest(FreezesCase):
    def setUp(self):
        super().setUp()
        self.as_role("owner")

    def test_a_freeze_is_stored_as_sent_with_production_by_default(self):
        res = self.create(app_ids=["a1"])

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(
            {
                k: res.json()[k]
                for k in (
                    "starts_at",
                    "ends_at",
                    "repeat",
                    "criticalities",
                    "app_ids",
                    "enabled",
                )
            },
            {
                "starts_at": "2026-11-27T18:00:00",
                "ends_at": "2026-11-30T08:00:00",
                "repeat": "weekly",
                "criticalities": ["critical", "high"],
                "app_ids": ["a1"],
                "enabled": True,
            },
        )

    def test_a_window_ends_after_it_starts(self):
        res = self.create(ends_at="2026-11-27T17:00")

        self.assertEqual(res.status_code, 400)
        self.assertIn("ends after it starts", res.text)

    def test_a_weekly_window_lasts_at_most_seven_days(self):
        self.assertEqual(self.create(ends_at="2026-12-05T18:01").status_code, 400)
        self.assertEqual(self.create(ends_at="2026-12-04T18:00").status_code, 201)
        self.assertEqual(
            self.create(repeat="none", ends_at="2027-01-04T08:00").status_code, 201
        )

    def test_it_holds_at_least_one_known_criticality(self):
        self.assertEqual(self.create(criticalities=[]).status_code, 422)
        self.assertEqual(self.create(criticalities=["prod"]).status_code, 422)

    def test_its_apps_belong_to_the_organization_or_to_its_project(self):
        self.assertEqual(self.create(app_ids=["nope"]).status_code, 400)
        self.assertEqual(self.create(app_ids=["a2"], project_id="p1").status_code, 400)
        self.assertEqual(self.create(app_ids=["a1"], project_id="p1").status_code, 201)
        self.assertEqual(self.create(app_ids=["a1", "a2"]).status_code, 201)

    def test_an_instant_with_an_offset_is_read_in_the_organization_zone(self):
        self.client.put(
            "/api/v1/settings/timezone",
            json={"timezone": "America/Sao_Paulo"},
            headers=self.h(),
        )
        res = self.create(
            starts_at="2026-11-27T21:00:00Z", ends_at="2026-11-30T11:00:00+00:00"
        )

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(res.json()["starts_at"], "2026-11-27T18:00:00")
        self.assertEqual(res.json()["ends_at"], "2026-11-30T08:00:00")

    def test_a_partial_change_keeps_the_rest_and_is_checked_whole(self):
        freeze = self.create().json()["id"]

        res = self.client.patch(
            f"/api/v1/freezes/{freeze}",
            json={"criticalities": ["critical"]},
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["criticalities"], ["critical"])
        self.assertEqual(res.json()["repeat"], "weekly")

        res = self.client.patch(
            f"/api/v1/freezes/{freeze}",
            json={"starts_at": "2026-12-01T00:00"},
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 400)


class TimezoneTest(FreezesCase):
    def test_only_owners_and_admins_set_the_zone_and_everyone_reads_it(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.client.put(
                    "/api/v1/settings/timezone",
                    json={"timezone": "Europe/Lisbon"},
                    headers=self.h(),
                )

                self.assertEqual(res.status_code, 200 if role in ADMINS else 403)
                self.assertEqual(
                    self.client.get(
                        "/api/v1/settings/timezone", headers=self.h()
                    ).json(),
                    {"timezone": "Europe/Lisbon"},
                )

    def test_an_unknown_zone_is_refused(self):
        self.as_role("owner")

        for zone in ("Mars/Olympus", " "):
            with self.subTest(zone=zone):
                res = self.client.put(
                    "/api/v1/settings/timezone",
                    json={"timezone": zone},
                    headers=self.h(),
                )

                self.assertEqual(res.status_code, 400, res.text)
