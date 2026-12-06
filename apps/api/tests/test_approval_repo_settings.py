"""Repository settings: a change shows a dry run first, is written on the code host once applied, and waits for an approval when the organization's policy holds it."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.testing.github import FakeGitHub
from tests.test_approval_gate import ApprovalCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

URL = "/api/v1/access/repo-settings"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class RepoSettingsCase(ApprovalCase):
    def setUp(self):
        super().setUp()
        self.as_role("owner")
        self.root = self.person("root", "Root", None, org_role="admin")
        self.github = FakeGitHub()
        self.github.repo("api")
        self.github.repo("web")
        self.github.repo("old", archived=True)
        patcher = mock.patch(
            "app.services.service_access.github.client", lambda token, url: self.github
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.assertEqual(
            self.client.post(
                "/api/v1/hosts",
                json={
                    "kind": "github",
                    "token": "ghp-x",
                    "username": "ana",
                    "default_owner": "acme",
                },
                headers=self.h(),
            ).status_code,
            201,
        )

    def put(self, apply: bool = False, token: str | None = None, **body):
        return self.client.put(
            URL, json={"apply": apply, **body}, headers=self.h(token)
        )

    def value(self, repo: str, field: str = "delete_branch_on_merge"):
        return self.github.documents[repo][field]


class ChangeTest(RepoSettingsCase):
    def test_a_dry_run_shows_each_repository_and_writes_nothing(self):
        res = self.put(delete_branch_on_merge=True)

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertFalse(body["apply"])
        self.assertFalse(body["applied"])
        self.assertEqual(
            [(r["repo"], r["before"], r["after"]) for r in body["repos"]],
            [
                (
                    "api",
                    {"delete_branch_on_merge": False},
                    {"delete_branch_on_merge": True},
                ),
                (
                    "web",
                    {"delete_branch_on_merge": False},
                    {"delete_branch_on_merge": True},
                ),
            ],
        )
        self.assertEqual(body["skipped"], {"old": "archived"})
        self.assertEqual(self.github.writes(), [])

    def test_applying_writes_every_repository_of_the_organization(self):
        res = self.put(True, delete_branch_on_merge=True, allow_auto_merge=True)

        self.assertEqual(res.status_code, 200, res.text)
        self.assertTrue(res.json()["applied"])
        for repo in ("api", "web"):
            self.assertTrue(self.value(repo))
            self.assertTrue(self.value(repo, "allow_auto_merge"))
        self.assertFalse(self.value("old"))

        shown = self.client.get("/api/v1/access/repo-settings", headers=self.h()).json()
        self.assertTrue(
            all(
                r["delete_branch_on_merge"]
                for r in shown["repos"]
                if r["repo"] != "old"
            )
        )

    def test_one_repository_only(self):
        res = self.put(True, repo="api", delete_branch_on_merge=True)

        self.assertEqual([r["repo"] for r in res.json()["repos"]], ["api"])
        self.assertTrue(self.value("api"))
        self.assertFalse(self.value("web"))

    def test_repositories_already_set_are_left_out(self):
        self.github.documents["api"]["delete_branch_on_merge"] = True

        res = self.put(True, delete_branch_on_merge=True)

        self.assertEqual([r["repo"] for r in res.json()["repos"]], ["web"])
        self.assertEqual(len(self.github.writes()), 1)

    def test_a_repository_the_host_refuses_is_reported_and_the_rest_change(self):
        self.github.denied.add("web")

        res = self.put(True, delete_branch_on_merge=True)

        body = res.json()
        self.assertTrue(body["applied"])
        self.assertEqual(list(body["errors"]), ["web"])
        self.assertIn("403", body["errors"]["web"])
        self.assertTrue(self.value("api"))
        self.assertFalse(self.value("web"))

    def test_a_change_names_a_setting(self):
        self.assertEqual(self.put(True).status_code, 400)

    def test_a_host_without_the_checks_is_refused(self):
        res = self.put(True, host="gitlab", delete_branch_on_merge=True)

        self.assertEqual(res.status_code, 400)
        self.assertIn("not available for this host", res.json()["detail"])

    def test_it_needs_org_manage(self):
        token = self.token("read,write,release")

        self.assertEqual(
            self.put(True, token, delete_branch_on_merge=True).status_code, 403
        )
        self.assertEqual(self.github.writes(), [])


class HeldChangeTest(RepoSettingsCase):
    def held(self, res) -> str:
        self.assertEqual(res.status_code, 202, res.text)
        body = res.json()
        self.assertEqual(body["message"], f"waiting for approval: {body['approval']}")

        return body["approval"]

    def test_the_policy_holds_it_until_approved(self):
        self.policy("repo_settings")

        id = self.held(self.put(True, delete_branch_on_merge=True))
        found = self.request(id, self.root)

        self.assertEqual(found["kind"], "repo_settings")
        self.assertIsNone(found["project"])
        self.assertEqual(found["snapshot"]["change"], "repo_settings.set")
        self.assertEqual(
            [r["repo"] for r in found["snapshot"]["repos"]], ["api", "web"]
        )
        self.assertEqual(self.github.writes(), [])

        self.decide(id, self.root)
        self.work()

        self.assertTrue(self.value("api"))
        self.assertTrue(self.value("web"))
        self.assertTrue(self.request(id, self.root)["snapshot"]["outcome"]["ok"])

    def test_a_dry_run_is_never_held(self):
        self.policy("repo_settings")

        res = self.put(False, delete_branch_on_merge=True)

        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.github.writes(), [])

    def test_nothing_to_change_is_not_held(self):
        self.policy("repo_settings")
        for repo in ("api", "web"):
            self.github.documents[repo]["delete_branch_on_merge"] = True

        res = self.put(True, delete_branch_on_merge=True)

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["repos"], [])
