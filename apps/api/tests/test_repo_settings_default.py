"""The organization's default repository settings: kept per organization, and written on a repository when its app joins the platform."""

from __future__ import annotations

from tests.test_approval_repo_settings import RepoSettingsCase

URL = "/api/v1/access/repo-settings/default"


class DefaultTest(RepoSettingsCase):
    def defaults(self):
        from app.services.service_access.defaults import RepoDefaults

        return RepoDefaults(self.app.state.db, self.app.state.sealer, self.org["id"])

    def test_nothing_is_set_until_it_is(self):
        res = self.client.get(URL, headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(
            res.json(), {"delete_branch_on_merge": None, "allow_auto_merge": None}
        )

    def test_the_default_is_kept_and_replaced(self):
        first = self.client.put(
            URL,
            json={"delete_branch_on_merge": True, "allow_auto_merge": True},
            headers=self.h(),
        )
        second = self.client.put(
            URL, json={"delete_branch_on_merge": True}, headers=self.h()
        )

        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(
            second.json(), {"delete_branch_on_merge": True, "allow_auto_merge": None}
        )
        self.assertEqual(self.client.get(URL, headers=self.h()).json(), second.json())
        self.assertEqual(self.github.writes(), [])

    def test_it_needs_org_manage(self):
        token = self.token("read,write,release")

        self.assertEqual(self.client.get(URL, headers=self.h(token)).status_code, 403)
        self.assertEqual(
            self.client.put(
                URL, json={"delete_branch_on_merge": True}, headers=self.h(token)
            ).status_code,
            403,
        )

    def test_changing_it_leaves_an_audit_event(self):
        from app.core.db.models import AuditEvent

        self.client.put(URL, json={"delete_branch_on_merge": True}, headers=self.h())

        with self.app.state.db.session() as s:
            kinds = [e.kind for e in s.query(AuditEvent).all()]

        self.assertIn("repo_settings.default_changed", kinds)


class ApplyTest(RepoSettingsCase):
    def apply(self, url: str):
        from app.services.service_access.defaults import RepoDefaults

        return RepoDefaults(
            self.app.state.db, self.app.state.sealer, self.org["id"]
        ).apply(url)

    def keep(self, **body):
        self.client.put(
            "/api/v1/access/repo-settings/default", json=body, headers=self.h()
        )

    def test_a_new_app_gets_the_default_on_its_repository_only(self):
        self.keep(delete_branch_on_merge=True)

        changed = self.apply("https://github.com/acme/api.git")

        self.assertEqual(changed, ["delete_branch_on_merge"])
        self.assertTrue(self.value("api"))
        self.assertFalse(self.value("web"))

    def test_without_a_default_nothing_is_written(self):
        self.assertEqual(self.apply("https://github.com/acme/api.git"), [])
        self.assertEqual(self.github.writes(), [])

    def test_a_repository_of_another_owner_is_left_alone(self):
        self.keep(delete_branch_on_merge=True)

        self.assertEqual(self.apply("https://github.com/other/api.git"), [])
        self.assertEqual(self.github.writes(), [])

    def test_a_repository_already_set_is_not_written(self):
        self.keep(delete_branch_on_merge=True)
        self.github.documents["api"]["delete_branch_on_merge"] = True

        self.assertEqual(self.apply("https://github.com/acme/api.git"), [])
        self.assertEqual(self.github.writes(), [])

    def test_a_repository_the_host_refuses_does_not_fail_the_app(self):
        self.keep(delete_branch_on_merge=True)
        self.github.denied.add("api")

        self.assertEqual(self.apply("https://github.com/acme/api.git"), [])
        self.assertFalse(self.value("api"))

    def test_a_url_that_names_no_repository_is_ignored(self):
        self.keep(delete_branch_on_merge=True)

        self.assertEqual(self.apply(""), [])
        self.assertEqual(self.apply("not a url"), [])
