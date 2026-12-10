"""Context entries on a project and on an app: who reads, writes and deletes them, the search, the size limit and the context prompts that carry them."""

from __future__ import annotations

import unittest

from tests.roles import MANAGERS, ROLES, RoleCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

PROJECT = "/api/v1/projects/p1/context"
APP = "/api/v1/projects/p1/apps/a1/context"
WRITERS = ("owner", "admin", "maintainer", "deployer", "developer")
NOTE = {"title": "Deploy notes", "body": "Run the **migrations** first.", "tags": []}


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ContextCase(RoleCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.as_role("owner")

    def add(self, base: str = APP, **body) -> dict:
        res = self.client.post(base, json={**NOTE, **body}, headers=self.h())
        assert res.status_code == 201, res.text

        return res.json()

    def titles(self, base: str = APP, **params) -> list[str]:
        res = self.client.get(base, params=params, headers=self.h())
        assert res.status_code == 200, res.text

        return [e["title"] for e in res.json()["items"]]


class CrudTest(ContextCase):
    def test_an_app_entry_is_created_read_changed_and_deleted(self):
        made = self.add(tags=["Ops", "ops", "db"])

        self.assertEqual(made["app_id"], "a1")
        self.assertIsNone(made["project_id"])
        self.assertEqual(made["tags"], ["ops", "db"])
        self.assertEqual(made["created_by"], self.user_id)

        got = self.client.get(f"{APP}/{made['id']}", headers=self.h())
        self.assertEqual(got.json()["body"], NOTE["body"])

        changed = self.client.patch(
            f"{APP}/{made['id']}", json={"title": "Release notes"}, headers=self.h()
        )
        self.assertEqual(changed.status_code, 200, changed.text)
        self.assertEqual(changed.json()["title"], "Release notes")
        self.assertEqual(changed.json()["body"], NOTE["body"])

        gone = self.client.delete(f"{APP}/{made['id']}", headers=self.h())
        self.assertEqual(gone.status_code, 204)
        self.assertEqual(
            self.client.get(f"{APP}/{made['id']}", headers=self.h()).status_code, 404
        )

    def test_project_and_app_entries_stay_apart(self):
        self.add(PROJECT, title="Project wide")
        self.add(title="App only")

        self.assertEqual(self.titles(PROJECT), ["Project wide"])
        self.assertEqual(self.titles(), ["App only"])

    def test_an_entry_of_another_app_is_not_found(self):
        made = self.add(PROJECT)

        res = self.client.get(f"{APP}/{made['id']}", headers=self.h())

        self.assertEqual(res.status_code, 404)

    def test_an_unknown_project_or_app_is_not_found(self):
        self.assertEqual(
            self.client.get(
                "/api/v1/projects/nope/context", headers=self.h()
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                "/api/v1/projects/p1/apps/nope/context", headers=self.h()
            ).status_code,
            404,
        )


class SearchTest(ContextCase):
    def test_q_matches_the_title_or_the_body_whatever_the_case(self):
        self.add(title="Deploy notes", body="nothing here")
        self.add(title="Database", body="Use the READ replica")
        self.add(title="Other", body="unrelated")

        self.assertEqual(set(self.titles(q="deploy")), {"Deploy notes"})
        self.assertEqual(set(self.titles(q="replica")), {"Database"})
        self.assertEqual(len(self.titles()), 3)

    def test_q_takes_wildcards_literally(self):
        self.add(title="100% uptime")
        self.add(title="1000 users")

        self.assertEqual(self.titles(q="100%"), ["100% uptime"])

    def test_tag_filters_on_one_tag(self):
        self.add(title="A", tags=["ops"])
        self.add(title="B", tags=["ops-team"])
        self.add(title="C")

        self.assertEqual(self.titles(tag="OPS"), ["A"])


class LimitsTest(ContextCase):
    def test_a_body_over_8_kb_is_refused_with_its_size(self):
        res = self.client.post(APP, json={**NOTE, "body": "é" * 4097}, headers=self.h())

        self.assertEqual(res.status_code, 413, res.text)
        self.assertEqual(res.json()["detail"]["code"], "context_too_large")
        self.assertIn("8194 bytes", res.json()["detail"]["detail"])

    def test_a_body_of_exactly_8_kb_is_kept(self):
        made = self.add(body="x" * 8192)

        self.assertEqual(len(made["body"]), 8192)

    def test_an_edit_over_8_kb_is_refused_and_changes_nothing(self):
        made = self.add()

        res = self.client.patch(
            f"{APP}/{made['id']}", json={"body": "x" * 9000}, headers=self.h()
        )

        self.assertEqual(res.status_code, 413)
        self.assertEqual(
            self.client.get(f"{APP}/{made['id']}", headers=self.h()).json()["body"],
            NOTE["body"],
        )

    def test_a_blank_title_or_a_bad_tag_is_refused(self):
        for body in (
            {"title": "  "},
            {"title": "t", "tags": ["two words"]},
            {"title": "t", "body": "a\x00b"},
        ):
            with self.subTest(body=body):
                res = self.client.post(APP, json=body, headers=self.h())

                self.assertEqual(res.status_code, 422)


class RolesTest(ContextCase):
    def test_every_role_on_the_project_reads_and_teamless_sees_nothing(self):
        self.add(title="Shared")

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.client.get(APP, headers=self.h())

                self.assertEqual(res.status_code, self.expected(role, ROLES), res.text)

    def test_developer_or_higher_writes(self):
        for base in (APP, PROJECT):
            for role in ROLES:
                with self.subTest(base=base, role=role):
                    self.as_role(role)
                    res = self.client.post(
                        base, json={**NOTE, "title": role}, headers=self.h()
                    )

                    self.assertEqual(
                        res.status_code,
                        self.expected(role, WRITERS, 201),
                        res.text,
                    )

    def test_maintainer_or_higher_deletes(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role("owner")
                made = self.add()
                self.as_role(role)
                res = self.client.delete(f"{APP}/{made['id']}", headers=self.h())

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS, 204), res.text
                )

    def test_the_list_says_what_the_caller_may_do(self):
        for role in ROLES[:-1]:
            with self.subTest(role=role):
                self.as_role(role)
                body = self.client.get(APP, headers=self.h()).json()

                self.assertEqual(body["can_write"], role in WRITERS)
                self.assertEqual(body["can_delete"], role in MANAGERS)

    def test_a_read_token_reads_but_does_not_write(self):
        made = self.add()
        token = self.token("read")

        self.assertEqual(self.client.get(APP, headers=self.h(token)).status_code, 200)
        self.assertEqual(
            self.client.post(APP, json=NOTE, headers=self.h(token)).status_code, 403
        )
        self.assertEqual(
            self.client.delete(
                f"{APP}/{made['id']}", headers=self.h(token)
            ).status_code,
            403,
        )

    def test_a_write_token_writes_and_an_owner_deletes_with_it(self):
        token = self.token("read write")
        res = self.client.post(APP, json=NOTE, headers=self.h(token))

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(
            self.client.delete(
                f"{APP}/{res.json()['id']}", headers=self.h(token)
            ).status_code,
            204,
        )


class PromptTest(ContextCase):
    def test_the_app_and_project_prompts_carry_their_entries(self):
        self.add(title="Ask the DBA", body="Before any schema change.", tags=["db"])
        self.add(PROJECT, title="Release window", body="Tuesdays only.")

        app = self.client.get(
            "/api/v1/projects/p1/apps/a1/context-prompt", headers=self.h()
        ).text
        project = self.client.get(
            "/api/v1/projects/p1/context/prompt", headers=self.h()
        ).text

        self.assertIn("## Team context", app)
        self.assertIn("### Ask the DBA", app)
        self.assertIn("Before any schema change.", app)
        self.assertIn("`db`", app)
        self.assertNotIn("Release window", app)
        self.assertIn("### Release window", project)
        self.assertNotIn("Ask the DBA", project)

    def test_no_entry_no_section(self):
        app = self.client.get(
            "/api/v1/projects/p1/apps/a1/context-prompt", headers=self.h()
        ).text

        self.assertNotIn("Team context", app)


class CascadeTest(ContextCase):
    def test_removing_the_app_removes_its_entries(self):
        from sqlalchemy import func, select

        from app.core.db.models import App
        from app.modules.context.models import ContextEntry

        self.add()

        with self.app.state.db.session() as s:
            s.delete(s.get(App, "a1"))

        with self.app.state.db.session() as s:
            self.assertEqual(s.scalar(select(func.count(ContextEntry.id))), 0)
