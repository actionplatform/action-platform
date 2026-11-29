"""The git-flow fix prompt: what the audit of an app's branch found as a brief, on the route the audit uses and with the same reach."""

from __future__ import annotations

import unittest

from tests.test_access import GateCase
from tests.test_briefs import MCPServer, ToolsExist

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class GitflowPromptTest(ToolsExist, GateCase):
    def seed(self, registry_id: str, branch: str, problems: list[str]) -> None:
        from app.repositories.workspace.snapshots import SnapshotStore

        self.client.get(f"/api/v1/apps/{registry_id}", headers=self.h())
        store = SnapshotStore(self.app.state.db)
        data, _ = store.get(registry_id)
        data["gitflow"] = {
            "branch": branch,
            "problems": problems,
            "checked_commits": 3,
            "ok": not problems,
        }
        data["commits"] = [
            {
                "sha": "c3c3c3c",
                "subject": "Fix login",
                "author": "Ana",
                "date": "2026-11-28",
            },
            {
                "sha": "b2b2b2b",
                "subject": "feat: form",
                "author": "Ana",
                "date": "2026-11-27",
            },
            {
                "sha": "a1a1a1a",
                "subject": "wip stuff",
                "author": "Ana",
                "date": "2026-11-26",
            },
        ]
        store.set(registry_id, data)

    def prompt(
        self, registry_id: str, accept: str | None = None, token: str | None = None
    ):
        headers = self.h(token)

        if accept:
            headers["Accept"] = accept

        return self.client.get(
            f"/api/v1/apps/{registry_id}/gitflow/prompt", headers=headers
        )

    def failing(self) -> str:
        registry_id = self.register()
        self.seed(
            registry_id,
            "login-fix",
            [
                "branch 'login-fix' is not git-flow: use <kind>/<code>[-slug], kind in x",
                "not a conventional commit: 'Fix login'",
                "not a conventional commit: 'wip stuff'",
            ],
        )

        return registry_id

    def test_a_failing_branch_is_a_brief_that_names_the_rules_and_the_steps(self):
        res = self.prompt(self.failing())
        text = res.text

        self.assertEqual(res.status_code, 200, text)
        self.assertTrue(res.headers["content-type"].startswith("text/markdown"))
        self.assertIn("# Fix the git-flow problems of", text)
        self.assertIn("## Rename the branch", text)
        self.assertIn("`feature/<issue>-login-fix`", text)
        self.assertIn("git branch -m login-fix feature/<issue>-login-fix", text)
        self.assertIn("action-platform push", text)
        self.assertNotIn("git push -u origin", text)
        self.assertIn("No platform tool deletes a remote branch", text)
        self.assertIn("git push origin --delete login-fix", text)
        self.assertIn("`push_branch`", text)
        self.assertIn("cannot rename the head of an open pull request", text)
        self.assertIn("## Reword the commits", text)
        self.assertIn("git rebase -i origin/", text)
        self.assertIn("`reword`", text)
        self.assertLess(text.index("`a1a1a1a`"), text.index("`c3c3c3c`"))
        self.assertIn("--force-with-lease", text)
        self.assertIn("## Rules you must follow", text)
        self.assertIn("## Final checklist", text)
        self.assertNotIn("git push --force origin", text)

    def test_json_when_the_caller_accepts_it(self):
        res = self.prompt(self.failing(), accept="application/json")

        self.assertEqual(res.status_code, 200, res.text)
        self.assertIn("## Goal", res.json()["markdown"])

    def test_only_the_commits_are_reworded_when_the_name_is_fine(self):
        registry_id = self.register()
        self.seed(
            registry_id, "feature/7-login", ["not a conventional commit: 'Fix login'"]
        )
        text = self.prompt(registry_id).text

        self.assertNotIn("## Rename the branch", text)
        self.assertIn("git push --force-with-lease origin feature/7-login", text)

    def test_a_passing_audit_has_nothing_to_fix(self):
        registry_id = self.register()
        self.seed(registry_id, "feature/7-login", [])
        text = self.prompt(registry_id).text

        self.assertIn("Nothing to fix", text)
        self.assertNotIn("## Reword the commits", text)

    def test_a_protected_branch_is_never_rewritten(self):
        registry_id = self.register()
        self.seed(registry_id, "main", ["not a conventional commit: 'Fix login'"])
        text = self.prompt(registry_id).text

        self.assertIn("## On a protected branch", text)
        self.assertNotIn("git rebase -i", text)
        self.assertNotIn("## Reword the commits", text)

    @unittest.skipUnless(MCPServer, "mcp is not installed")
    def test_it_names_only_tools_that_exist(self):
        from app.repositories.workspace.source import get_registry
        from app.services.workspace.gitflow_prompt import GitflowPrompt
        from app.services.workspace.snapshot import SnapshotService

        registry_id = self.failing()

        with self.app.state.db.session() as db:
            builder = GitflowPrompt(db, SnapshotService(get_registry()))
            builder.build(registry_id)

        self.assertIn("gitflow_audit", builder.tools)
        self.assertToolsExist(builder.tools)

    def test_it_is_read_like_the_audit_it_comes_from(self):
        registry_id = self.failing()
        from app.core.db.models import Member

        with self.app.state.db.session() as s:
            s.query(Member).update({"role": "viewer"})

        self.client.get("/api/v1/me", headers=self.h())
        self.assertEqual(self.prompt(registry_id).status_code, 200)
        nested = self.client.get(
            "/api/v1/projects/p1/apps/a1/gitflow/prompt", headers=self.h()
        )
        self.assertEqual(nested.status_code, 200, nested.text)
        self.assertEqual(self.prompt("nope").status_code, 404)
        from app.core.db.models import App

        with self.app.state.db.session() as s:
            s.add(App(id="a2", project_id="p1", registry_id="elsewhere", name="other"))

        narrow = self.token(f"read org:{self.org['id']} project:p1 app:a2")
        self.assertEqual(self.prompt(registry_id, token=narrow).status_code, 404)
