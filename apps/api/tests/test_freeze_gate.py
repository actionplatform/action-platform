"""A deploy to a scope a freeze holds now fails the `scope.freeze` readiness check, for every role and forced or not; a hotfix release passes and waits for an approval; the readiness of a release shows the check."""

from __future__ import annotations

import json
import unittest
from datetime import timedelta

from action_platform.core.context import Check
from app.services.jobs.kinds import Kind
from tests.roles import MANAGERS, RELEASERS, ROLES
from tests.test_deploy_gate import DeployGateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class FreezeGateCase(DeployGateCase):
    def setUp(self):
        super().setUp()
        self.stored("prod", [Check("aws.permissions", True, "ok")])

    def freeze(
        self,
        name: str = "Release night",
        criticalities: tuple[str, ...] = ("high", "critical"),
        app_ids: tuple[str, ...] = (),
        project_id: str | None = None,
        enabled: bool = True,
        start: timedelta = timedelta(hours=-1),
        end: timedelta = timedelta(hours=2),
        zone: str = "UTC",
    ) -> str:
        from app.core.shared.clock import now, zone_of
        from app.modules.governance.models import Freeze
        from app.modules.governance.services.freezes.windows import local_of

        with self.app.state.db.session() as s:
            local = local_of(now(), zone_of(zone))
            row = Freeze(
                id=f"f-{name}",
                organization_id=self.org["id"],
                project_id=project_id,
                name=name,
                starts_at=local + start,
                ends_at=local + end,
                repeat="none",
                criticalities=json.dumps(list(criticalities)),
                app_ids=json.dumps(list(app_ids)),
                enabled=enabled,
            )
            s.add(row)

            return row.id

    def organization_zone(self, zone: str) -> None:
        from app.core.db.models import OrganizationSetting

        with self.app.state.db.session() as s:
            s.add(
                OrganizationSetting(
                    organization_id=self.org["id"],
                    git_author_name="Action Platform",
                    git_author_email="cloud@actionplatform.io",
                    timezone=zone,
                )
            )

    def deploy_safety(self) -> list[dict]:
        from sqlalchemy import select

        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            return [
                json.loads(j.payload)["body"].get("safety")
                for j in s.scalars(select(Job).where(Job.kind == Kind.DEPLOY))
            ]

    def hotfix(self) -> None:
        from app.core.db.models import Release

        with self.app.state.db.session() as s:
            s.get(Release, self.release_id).shape = "hotfix"


class FrozenScopeTest(FreezeGateCase):
    def test_a_frozen_scope_refuses_the_deploy_for_every_role_that_may_deploy(self):
        self.freeze()

        for role in ROLES:
            with self.subTest(role=role):
                self.clear_deploys()
                self.as_role(role)
                res = self.deploy()

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS, 409), res.text
                )

                if res.status_code == 409:
                    self.assertEqual(res.json()["detail"]["code"], "frozen")
                    self.assertIn("scope.freeze", res.text)
                    self.assertIn("Release night", res.text)

        self.assertEqual(self.deploy_jobs(), [])

    def test_a_scope_of_another_criticality_is_not_held(self):
        self.freeze(criticalities=("critical",))

        self.assertEqual(self.deploy().status_code, 202)

    def test_a_dev_scope_is_not_held_by_a_production_freeze(self):
        self.freeze()

        self.assertEqual(self.deploy(stage="dev").status_code, 202)

    def test_a_freeze_for_other_apps_does_not_hold_this_one(self):
        self.freeze(app_ids=("another-app",))

        self.assertEqual(self.deploy().status_code, 202)

    def test_a_freeze_of_another_project_does_not_hold_this_one(self):
        from app.core.db.models import Project

        with self.app.state.db.session() as s:
            s.add(
                Project(
                    id="p2", organization_id=self.org["id"], name="Other", slug="other"
                )
            )

        self.freeze(project_id="p2")

        self.assertEqual(self.deploy().status_code, 202)

    def test_a_freeze_of_this_project_holds_it(self):
        self.freeze(project_id="p1")

        self.assertEqual(self.deploy().status_code, 409)

    def test_a_freeze_switched_off_holds_nothing(self):
        self.freeze(enabled=False)

        self.assertEqual(self.deploy().status_code, 202)

    def test_a_freeze_already_lifted_or_still_ahead_holds_nothing(self):
        self.freeze("past", start=timedelta(hours=-3), end=timedelta(hours=-1))
        self.freeze("ahead", start=timedelta(hours=1), end=timedelta(hours=3))

        self.assertEqual(self.deploy().status_code, 202)

    def test_the_window_is_read_in_the_organization_time_zone(self):
        self.organization_zone("Asia/Tokyo")
        self.freeze("tokyo", zone="Asia/Tokyo")

        self.assertEqual(self.deploy().status_code, 409)

    def test_a_window_in_another_zone_does_not_hold_now(self):
        self.organization_zone("Asia/Tokyo")
        self.freeze("utc wall clock", zone="UTC")

        self.assertEqual(self.deploy().status_code, 202)

    def test_a_dry_run_sees_the_same_check(self):
        self.freeze()

        res = self.deploy(dry_run=True)

        self.assertEqual(res.status_code, 409, res.text)


class ForcedThroughFreezeTest(FreezeGateCase):
    def test_forcing_does_not_pass_a_freeze_for_any_role(self):
        self.freeze()

        for role in ROLES:
            with self.subTest(role=role):
                self.clear_deploys()
                self.as_role(role)
                res = self.deploy(force=True, reason="incident 42")

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS, 409), res.text
                )

                if res.status_code == 409:
                    self.assertEqual(res.json()["detail"]["code"], "frozen")
                    self.assertIn("scope.freeze", res.text)
                    self.assertIn("A forced deploy does not pass a freeze", res.text)

        self.assertEqual(self.deploy_jobs(), [])

    def test_a_forced_hotfix_still_waits_for_an_approval(self):
        self.freeze()
        self.hotfix()

        for role in ROLES:
            with self.subTest(role=role):
                self.clear_deploys()
                self.as_role(role)
                res = self.deploy(force=True, reason="incident 42")

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS, 202), res.text
                )

                if res.status_code == 202:
                    [safety] = self.deploy_safety()
                    self.assertTrue(safety["manual_approval"])
                    self.assertFalse(safety["skip_approval_on_first_deploy"])


class HotfixThroughFreezeTest(FreezeGateCase):
    def test_a_hotfix_passes_and_waits_for_an_approval(self):
        self.freeze()
        self.hotfix()

        for role in ROLES:
            with self.subTest(role=role):
                self.clear_deploys()
                self.as_role(role)
                res = self.deploy(
                    safety={"skip_approval_on_first_deploy": True},
                    reason="checkout is down",
                )

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS, 202), res.text
                )

                if res.status_code == 202:
                    [safety] = self.deploy_safety()
                    self.assertTrue(safety["manual_approval"])
                    self.assertFalse(safety["skip_approval_on_first_deploy"])

    def test_a_hotfix_during_a_freeze_names_its_reason(self):
        self.freeze()
        self.hotfix()

        for role in ROLES:
            with self.subTest(role=role):
                self.clear_deploys()
                self.as_role(role)
                res = self.deploy(reason="  ")

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS, 400), res.text
                )

                if res.status_code == 400:
                    self.assertIn("name its reason", res.text)

        self.assertEqual(self.deploy_jobs(), [])

    def test_an_unchecked_hotfix_is_checked_first_and_asks_for_its_reason_after(self):
        from app.core.db.models import Release, Scope
        from app.repositories.releases import ReleaseStore

        self.freeze()

        with self.app.state.db.session() as s:
            s.get(Scope, "scope-prod").criticality = "critical"
            fresh = ReleaseStore(s).ensure("a1", "v1.2.4", "git").id
            s.get(Release, fresh).shape = "hotfix"

        res = self.deploy(version="1.2.4")

        self.assertEqual(res.status_code, 409, res.text)
        self.assertEqual(res.json()["detail"]["code"], "readiness_pending")
        self.assertEqual(self.readiness_jobs(), ["readiness:v1.2.4:prod"])

    def test_its_dry_run_needs_no_reason(self):
        self.freeze()
        self.hotfix()

        self.assertNotIn("name its reason", self.deploy(dry_run=True).text)

    def test_the_reason_reaches_the_deploy_job(self):
        self.freeze()
        self.hotfix()

        from sqlalchemy import select

        from app.core.db.models import Job

        self.assertEqual(self.deploy(reason=" checkout is down ").status_code, 202)

        with self.app.state.db.session() as s:
            [job] = s.scalars(select(Job).where(Job.kind == Kind.DEPLOY)).all()
            self.assertEqual(
                json.loads(job.payload)["body"]["reason"], "checkout is down"
            )

    def test_a_hotfix_outside_a_freeze_keeps_the_safety_it_asked_for(self):
        self.hotfix()

        self.assertEqual(self.deploy().status_code, 202)
        self.assertEqual(self.deploy_safety(), [None])


class FrozenReadinessTest(FreezeGateCase):
    def readiness(self) -> dict:
        res = self.client.get(
            "/api/v1/projects/p1/apps/a1/releases/v1.2.3/readiness", headers=self.h()
        )
        self.assertEqual(res.status_code, 200, res.text)

        return {row["stage"]: row for row in res.json()}

    def freeze_checks(self, row: dict) -> list[dict]:
        return [c for c in row["checks"] if c["id"] == "scope.freeze"]

    def test_a_held_stage_is_blocked_by_the_freeze_check(self):
        self.freeze()

        prod = self.readiness()["prod"]

        self.assertEqual(prod["verdict"], "blocked")
        self.assertFalse(prod["ok"])
        [check] = self.freeze_checks(prod)
        self.assertEqual(check["severity"], "error")
        self.assertIn("Release night", check["detail"])

    def test_a_hotfix_shows_the_freeze_as_a_warning(self):
        self.freeze()
        self.hotfix()

        prod = self.readiness()["prod"]

        self.assertEqual(prod["verdict"], "ok")
        [check] = self.freeze_checks(prod)
        self.assertEqual(check["severity"], "warning")
        self.assertIn("approval", check["fix"])

    def test_without_a_freeze_the_readiness_is_what_was_checked(self):
        prod = self.readiness()["prod"]

        self.assertEqual(prod["verdict"], "ok")
        self.assertEqual(self.freeze_checks(prod), [])
