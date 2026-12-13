"""The GitHub App's installations read with the app's own token, before any account is connected."""

from __future__ import annotations

from unittest import mock

from action_platform.core.exception import ProviderError
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.integrations.hosts.github_app import GithubApp
from tests.test_access import GateCase

URL = "/api/v1/integrations/github/installations"
FULL = {
    "administration": "write",
    "contents": "write",
    "actions": "write",
    "members": "write",
}
INSTALLATIONS = [
    {
        "id": 1,
        "account": {
            "login": "acme",
            "type": "Organization",
            "avatar_url": "https://avatars.githubusercontent.com/u/1",
            "html_url": "https://github.com/acme",
        },
        "target_type": "Organization",
        "repository_selection": "all",
        "permissions": FULL,
        "suspended_at": None,
    },
    {
        "id": 2,
        "account": {"login": "ada", "type": "User"},
        "target_type": "User",
        "repository_selection": "selected",
        "permissions": FULL,
        "suspended_at": "2026-12-01T10:00:00Z",
    },
]


class AppInstallationsTest(GateCase):
    def store(self) -> None:
        with self.app.state.db.session() as s:
            IntegrationsDirectory(s, self.app.state.sealer).save_oauth_app(
                self.org["id"],
                "github",
                "cid",
                "sec",
                None,
                "ap",
                app_id="1",
                private_key="pem",
            )

    def test_installations_answer_the_access_report_shape(self):
        self.store()

        with mock.patch.object(GithubApp, "installations", return_value=INSTALLATIONS):
            res = self.client.get(URL, headers=self.h())

        self.assertEqual(res.status_code, 200)
        rows = res.json()
        self.assertEqual([r["account"] for r in rows], ["acme", "ada"])
        self.assertEqual(rows[0]["status"], "installed_all")
        self.assertEqual(rows[0]["avatar"], "https://avatars.githubusercontent.com/u/1")
        self.assertEqual(rows[0]["installationId"], "1")
        self.assertEqual(rows[1]["status"], "suspended")
        self.assertEqual(rows[1]["kind"], "user")

    def test_without_an_app_key_it_is_refused(self):
        self.assertEqual(self.client.get(URL, headers=self.h()).status_code, 400)

    def test_a_github_failure_is_a_bad_gateway(self):
        self.store()

        with mock.patch.object(
            GithubApp, "installations", side_effect=ProviderError("401 from GitHub")
        ):
            res = self.client.get(URL, headers=self.h())

        self.assertEqual(res.status_code, 502)


class PagesTest(GateCase):
    def test_installations_read_every_page(self):
        app = GithubApp("1", "pem", "ap")
        pages = [[{"id": n} for n in range(100)], [{"id": 100}]]

        with (
            mock.patch.object(GithubApp, "_headers", return_value={}),
            mock.patch(
                "app.services.integrations.hosts.github_app.http.get_json",
                side_effect=pages,
            ) as get,
        ):
            found = app.installations()

        self.assertEqual(len(found), 101)
        self.assertIn("page=2", get.call_args_list[1].args[0])
