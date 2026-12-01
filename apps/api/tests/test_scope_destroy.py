from __future__ import annotations

import json

from tests.roles import MANAGERS, ROLES
from tests.test_approval_gate import BASE
from tests.test_frozen_scope import FrozenScopeCase


class DestroyCase(FrozenScopeCase):
    def setUp(self):
        super().setUp()
        self.torn: list[tuple[str, str | None]] = []
        self.target.delete = lambda ctx: self.torn.append((self.target.name, ctx.stage))

    def destroy(self, name: str = "prod", token=None, **body):
        return self.client.post(
            f"{BASE}/scopes/{name}/destroy", json=body or None, headers=self.h(token)
        )

    def jobs(self) -> list[dict]:
        from sqlalchemy import select

        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            return [
                {
                    "kind": j.kind,
                    "status": j.status,
                    "error": j.error,
                    **json.loads(j.payload),
                }
                for j in s.scalars(select(Job).where(Job.kind == "destroy_scope"))
            ]


class DestroyRolesTest(DestroyCase):
    def test_owners_admins_and_maintainers_queue_it_and_nobody_else(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.clear()
                self.as_role(role)
                res = self.destroy()

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS, 202), res.text
                )
                self.assertEqual(len(self.jobs()), 1 if role in MANAGERS else 0)

                if res.status_code == 202:
                    body = res.json()
                    self.assertEqual(body["status"], "queued")
                    self.assertEqual(body["poll"], f"/api/v1/jobs/{body['job']}")

    def test_a_deployer_is_refused_for_want_of_project_manage(self):
        self.as_role("deployer")

        res = self.destroy()

        self.assertEqual(res.status_code, 403, res.text)
        self.assertIn("project.manage", res.text)

    def test_the_job_tears_the_scope_down_and_records_who_asked(self):
        self.as_role("maintainer")

        self.assertEqual(self.destroy(target="mock").status_code, 202)
        self.work()

        self.assertEqual(self.torn, [("mock", "prod")])
        job = self.jobs()[0]
        self.assertEqual(job["status"], "done", job["error"])
        self.assertEqual(job["user_id"], self.user_id)
        self.assertEqual(job["body"], {"stage": "prod", "target": "mock"})
        self.assertEqual(job["path"], f"apps/{self.registry_id}/scopes/prod/destroy")

    def test_without_a_target_every_target_of_the_scope_is_torn_down(self):
        self.as_role("owner")

        self.assertEqual(self.destroy("dev").status_code, 202)
        self.work()

        self.assertEqual(self.torn, [("mock", "dev")])

    def test_a_target_that_cannot_be_torn_down_fails_the_job(self):
        del self.target.delete
        self.as_role("owner")

        self.destroy()
        self.work()

        job = self.jobs()[0]
        self.assertEqual(job["status"], "failed")
        self.assertIn("cannot delete", job["error"])

    def test_another_target_of_the_same_scope_is_its_own_job(self):
        self.as_role("owner")

        first = self.destroy(target="api").json()["job"]
        again = self.destroy(target="api").json()["job"]
        other = self.destroy(target="worker").json()["job"]

        self.assertEqual(first, again)
        self.assertNotEqual(first, other)
        self.assertEqual(len(self.jobs()), 2)

    def test_an_unknown_scope_is_not_found(self):
        self.as_role("owner")

        res = self.destroy("nowhere")

        self.assertEqual(res.status_code, 404, res.text)
        self.assertEqual(self.jobs(), [])

    def test_anonymous_is_refused(self):
        res = self.client.post(f"{BASE}/scopes/prod/destroy")

        self.assertEqual(res.status_code, 401)


class DestroyTokensTest(DestroyCase):
    def setUp(self):
        super().setUp()
        self.as_role("owner")

    def test_the_token_needs_both_the_release_and_the_admin_scope(self):
        for scope, status in (
            ("read", 403),
            ("read write", 403),
            ("read write release", 403),
            ("read write admin", 403),
            ("read release admin", 202),
        ):
            with self.subTest(scope=scope):
                self.clear()
                res = self.destroy(token=self.token(scope))

                self.assertEqual(res.status_code, status, res.text)

    def test_a_token_that_does_not_reach_the_app_finds_nothing(self):
        from app.core.db.models import App, Project

        with self.app.state.db.session() as s:
            s.add(
                Project(id="p2", organization_id=self.org["id"], name="Ops", slug="ops")
            )
            s.flush()
            s.add(App(id="a2", project_id="p2", registry_id="r-ops", name="ops"))

        for scope in (
            "read release admin project:p2",
            "read release admin project:p2 app:a2",
        ):
            with self.subTest(scope=scope):
                res = self.destroy(token=self.token(scope))

                self.assertEqual(res.status_code, 404, res.text)

        self.assertEqual(self.jobs(), [])

    def test_a_token_limited_to_the_app_reaches_it(self):
        res = self.destroy(token=self.token("read release admin project:p1 app:a1"))

        self.assertEqual(res.status_code, 202, res.text)

    def test_another_organizations_user_finds_nothing(self):
        bob = self.outsider()

        for headers in ({}, {"X-Organization": self.org["id"]}):
            with self.subTest(headers=headers):
                res = self.client.post(
                    f"{BASE}/scopes/prod/destroy", headers={**self.h(bob), **headers}
                )

                self.assertIn(res.status_code, (403, 404), res.text)

        self.assertEqual(self.jobs(), [])


class DestroyFrozenTest(DestroyCase):
    def test_no_role_tears_a_frozen_scope_down(self):
        self.freeze()

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.destroy("edge")

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS, 409), res.text
                )

                if res.status_code == 409:
                    self.assertEqual(res.json()["detail"]["code"], "frozen")
                    self.assertIn("scope.freeze", res.text)

        self.assertEqual(self.jobs(), [])

    def test_a_scope_the_freeze_does_not_hold_is_torn_down(self):
        self.freeze()
        self.as_role("owner")

        self.assertEqual(self.destroy("dev").status_code, 202)

    def test_a_freeze_that_begins_after_the_job_was_queued_stops_it(self):
        self.as_role("owner")
        self.assertEqual(self.destroy("edge").status_code, 202)
        self.freeze()

        self.work()

        self.assertEqual(self.torn, [])
        job = self.jobs()[0]
        self.assertEqual(job["status"], "failed")
        self.assertIn("scope.freeze", job["error"])


class DestroyPolicyTest(DestroyCase):
    def test_no_approval_policy_action_holds_it(self):
        for action in ("app_settings", "deploy_critical", "deploy_high_medium"):
            self.policy(action)

        self.as_role("maintainer")
        res = self.destroy("edge")

        self.assertEqual(res.status_code, 202, res.text)
        self.assertNotIn("approval", res.json())
