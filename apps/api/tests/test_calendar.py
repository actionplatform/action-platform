"""The calendar: a month in the organization's zone, Monday first, with production deploys per day and app aggregated from the deployment records, the freeze bands, and the deploys a freeze would have held."""

from __future__ import annotations

import json
import unittest
from datetime import date, datetime

from app.modules.governance.services.freezes.calendar import grid, month_of
from tests.roles import ROLES, RoleCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


class GridTest(unittest.TestCase):
    def test_the_grid_runs_monday_to_sunday_around_the_month(self):
        days = grid(date(2026, 11, 1))

        self.assertEqual(days[0], date(2026, 10, 26))
        self.assertEqual(days[-1], date(2026, 12, 6))
        self.assertEqual(len(days), 42)
        self.assertEqual({d.weekday() for d in days[::7]}, {0})

    def test_a_month_starting_on_monday_starts_the_grid(self):
        days = grid(date(2027, 2, 1))

        self.assertEqual(
            (days[0], days[-1], len(days)), (date(2027, 2, 1), date(2027, 2, 28), 28)
        )

    def test_the_month_is_yyyy_mm_or_this_one(self):
        from app.core.errors import Invalid

        self.assertEqual(month_of("2026-12", date(2026, 11, 30)), date(2026, 12, 1))
        self.assertEqual(month_of(None, date(2026, 11, 30)), date(2026, 11, 1))

        for bad in ("2026-13", "december", "2026-1-1"):
            with self.subTest(bad=bad), self.assertRaises(Invalid):
                month_of(bad, date(2026, 11, 30))


@unittest.skipUnless(TestClient, "fastapi is not installed")
class CalendarCase(RoleCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import App, Project, Scope

        self.register()

        with self.app.state.db.session() as s:
            s.add(App(id="a3", project_id="p1", registry_id="r3", name="api"))
            s.add(
                Project(
                    id="p2", organization_id=self.org["id"], name="Other", slug="other"
                )
            )
            s.flush()
            s.add(App(id="a2", project_id="p2", registry_id="r2", name="other"))

            for app, name, criticality in (
                ("a1", "prod", "high"),
                ("a1", "dev", "test"),
                ("a3", "live", "critical"),
                ("a2", "prod", "high"),
            ):
                s.add(
                    Scope(
                        id=f"{app}-{name}",
                        app_id=app,
                        name=name,
                        kind="web",
                        criticality=criticality,
                    )
                )

        self.as_role("owner")
        self.n = 0

    def shipped(
        self, app: str, stage: str, version: str, at: datetime, status: str = "success"
    ) -> None:
        from app.core.db.models import Deployment

        self.n += 1

        with self.app.state.db.session() as s:
            s.add(
                Deployment(
                    id=f"d{self.n}",
                    app_id=app,
                    target="lambda",
                    kind="aws/lambda",
                    stage=stage,
                    version=version,
                    status=status,
                    executor="platform",
                    external_ref=f"ref{self.n}",
                    started_at=at,
                    finished_at=at,
                )
            )

    def freeze(
        self, enabled: bool = True, project_id: str | None = None, **values
    ) -> None:
        from app.modules.governance.models import Freeze

        with self.app.state.db.session() as s:
            s.add(
                Freeze(
                    id=f"f{values.get('name', 'Weekend')}",
                    organization_id=self.org["id"],
                    project_id=project_id,
                    name=values.get("name", "Weekend"),
                    starts_at=values.get("starts_at", datetime(2026, 11, 27, 18, 0)),
                    ends_at=values.get("ends_at", datetime(2026, 11, 30, 8, 0)),
                    repeat=values.get("repeat", "weekly"),
                    criticalities=json.dumps(
                        values.get("criticalities", ["high", "critical"])
                    ),
                    app_ids=json.dumps(values.get("app_ids", [])),
                    enabled=enabled,
                )
            )

    def zone(self, name: str) -> None:
        self.client.put(
            "/api/v1/settings/timezone", json={"timezone": name}, headers=self.h()
        )

    def calendar(self, **params) -> dict:
        res = self.client.get(
            "/api/v1/calendar", params={"month": "2026-11", **params}, headers=self.h()
        )
        assert res.status_code == 200, res.text

        return res.json()

    @staticmethod
    def day(body: dict, when: str) -> dict:
        return next(d for d in body["days"] if d["date"] == when)


class DeploysTest(CalendarCase):
    def test_production_deploys_are_counted_per_day_and_app_with_the_last_version(self):
        self.shipped("a1", "prod", "1.0.0", datetime(2026, 11, 24, 10, 0))
        self.shipped("a1", "prod", "1.0.1", datetime(2026, 11, 24, 15, 0))
        self.shipped("a3", "live", "0.5.0", datetime(2026, 11, 24, 12, 0))
        self.shipped("a1", "dev", "1.0.2", datetime(2026, 11, 24, 16, 0))
        self.shipped(
            "a1", "prod", "1.0.3", datetime(2026, 11, 24, 17, 0), status="failure"
        )
        self.shipped(
            "a1", "prod", "1.0.4", datetime(2026, 11, 25, 9, 0), status="verified"
        )

        body = self.calendar()

        self.assertEqual(
            [
                (r["app"], r["count"], r["last_version"])
                for r in self.day(body, "2026-11-24")["deploys"]
            ],
            [("api", 1, "0.5.0"), ("demo", 2, "1.0.1")],
        )
        self.assertEqual(
            [(r["app"], r["count"]) for r in self.day(body, "2026-11-25")["deploys"]],
            [("demo", 1)],
        )
        self.assertEqual(body["month"], "2026-11")
        self.assertEqual(len(body["days"]), 42)

    def test_a_stage_named_prod_without_a_scope_row_counts(self):
        from app.core.db.models import App

        with self.app.state.db.session() as s:
            s.add(App(id="a4", project_id="p1", registry_id="r4", name="legacy"))

        self.shipped("a4", "production", "2.0.0", datetime(2026, 11, 10, 10, 0))
        self.shipped("a4", "staging", "2.0.1", datetime(2026, 11, 10, 11, 0))

        self.assertEqual(
            [
                (r["app"], r["count"])
                for r in self.day(self.calendar(), "2026-11-10")["deploys"]
            ],
            [("legacy", 1)],
        )

    def test_the_app_filter_keeps_one_app(self):
        self.shipped("a1", "prod", "1.0.0", datetime(2026, 11, 24, 10, 0))
        self.shipped("a3", "live", "0.5.0", datetime(2026, 11, 24, 12, 0))

        body = self.calendar(app="a3")

        self.assertEqual(
            [r["app"] for r in self.day(body, "2026-11-24")["deploys"]], ["api"]
        )
        self.assertEqual({a["name"] for a in body["apps"]}, {"demo", "api", "other"})

    def test_an_app_the_caller_does_not_see_is_not_found(self):
        self.as_role("developer")

        res = self.client.get(
            "/api/v1/calendar", params={"app": "a2"}, headers=self.h()
        )

        self.assertEqual(res.status_code, 404)

    def test_a_bad_month_is_refused(self):
        res = self.client.get(
            "/api/v1/calendar", params={"month": "11-2026"}, headers=self.h()
        )

        self.assertEqual(res.status_code, 400)

    def test_days_follow_the_organization_zone(self):
        self.shipped("a1", "prod", "1.0.0", datetime(2026, 11, 25, 1, 0))
        self.zone("America/Sao_Paulo")

        body = self.calendar()

        self.assertEqual(
            [r["count"] for r in self.day(body, "2026-11-24")["deploys"]], [1]
        )
        self.assertEqual(self.day(body, "2026-11-25")["deploys"], [])
        self.assertEqual(body["timezone"], "America/Sao_Paulo")

    def test_each_role_sees_the_deploys_of_the_projects_it_reaches(self):
        self.shipped("a1", "prod", "1.0.0", datetime(2026, 11, 24, 10, 0))
        self.shipped("a2", "prod", "3.0.0", datetime(2026, 11, 24, 11, 0))

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                apps = [
                    r["app"] for r in self.day(self.calendar(), "2026-11-24")["deploys"]
                ]

                if role in ("owner", "admin"):
                    self.assertEqual(apps, ["demo", "other"])
                elif role == "teamless":
                    self.assertEqual(apps, [])
                else:
                    self.assertEqual(apps, ["demo"])


class FreezeBandTest(CalendarCase):
    def test_a_weekly_freeze_falls_from_all_day_and_until(self):
        self.freeze()
        body = self.calendar()

        def band(when: str) -> list:
            return [
                (b["name"], b["starts"], b["ends"])
                for b in self.day(body, when)["freezes"]
            ]

        self.assertEqual(band("2026-11-27"), [("Weekend", "18:00", None)])
        self.assertEqual(band("2026-11-28"), [("Weekend", None, None)])
        self.assertEqual(band("2026-11-30"), [("Weekend", None, "08:00")])
        self.assertEqual(band("2026-11-25"), [])
        self.assertEqual(band("2026-11-20"), [])
        self.assertEqual([f["name"] for f in body["freezes"]], ["Weekend"])

    def test_a_deploy_inside_an_enabled_freeze_is_counted_as_held(self):
        self.freeze()
        self.shipped("a1", "prod", "1.0.0", datetime(2026, 11, 28, 10, 0))
        self.shipped("a1", "prod", "1.0.1", datetime(2026, 11, 30, 9, 0))
        body = self.calendar()

        self.assertEqual(self.day(body, "2026-11-28")["held"], 1)
        self.assertEqual(self.day(body, "2026-11-30")["held"], 0)

    def test_a_freeze_switched_off_draws_no_band_and_holds_nothing(self):
        self.freeze(enabled=False)
        self.shipped("a1", "prod", "1.0.0", datetime(2026, 11, 28, 10, 0))
        body = self.calendar()

        self.assertEqual(self.day(body, "2026-11-28")["freezes"], [])
        self.assertEqual(self.day(body, "2026-11-28")["held"], 0)
        self.assertEqual([f["enabled"] for f in body["freezes"]], [False])

    def test_held_follows_the_criticality_and_apps_of_the_freeze(self):
        self.freeze(criticalities=["critical"])
        self.shipped("a1", "prod", "1.0.0", datetime(2026, 11, 28, 10, 0))
        self.shipped("a3", "live", "0.5.0", datetime(2026, 11, 28, 11, 0))

        self.assertEqual(self.day(self.calendar(), "2026-11-28")["held"], 1)

    def test_the_app_filter_draws_only_the_freezes_that_hold_that_app(self):
        self.freeze(name="Demo only", app_ids=["a1"])
        self.freeze(name="Other project", project_id="p2")

        def names(body: dict) -> set[str]:
            return {b["name"] for b in self.day(body, "2026-11-28")["freezes"]}

        self.assertEqual(names(self.calendar(app="a3")), set())
        self.assertEqual(names(self.calendar(app="a1")), {"Demo only"})
        self.assertEqual(names(self.calendar(app="a2")), {"Other project"})

    def test_a_project_freeze_is_drawn_only_for_whoever_reaches_the_project(self):
        self.freeze(name="Other project", project_id="p2")
        self.freeze(name="Everyone")

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                names = {
                    b["name"]
                    for b in self.day(self.calendar(), "2026-11-28")["freezes"]
                }

                self.assertEqual(
                    names,
                    {"Everyone", "Other project"}
                    if role in ("owner", "admin")
                    else {"Everyone"},
                )
