"""The app context prompt: what the platform knows about one app as a brief for a coding agent, with the permission of reading the app."""

from __future__ import annotations

import json
import unittest
from datetime import datetime

from tests.test_briefs import ToolsExist
from tests.test_security_scan import LOCK, SecurityCase

BASE = "/api/v1/projects/p1/apps/a1/context-prompt"
TARGETS = {
    "targets": [
        {"name": "web", "kind": "dokploy", "run_by": "platform", "stages": ["prod"]}
    ]
}


class AppContextPromptTest(ToolsExist, SecurityCase):
    def prepared(self) -> None:
        from app.core.db.models import App, CiHost, Deployment
        from app.repositories.configuration.config_store import ConfigStore

        self.scopes("prod", "dev")
        self.deploy("prod", "v1.0.0", datetime(2026, 11, 1))
        self.host.refs["v1.0.0"] = {
            "package-lock.json": json.dumps(LOCK),
            "package.json": "{}",
        }
        self.scan()
        store = ConfigStore(self.app.state.db)
        store.set(
            self.registry_id,
            {
                **(store.get(self.registry_id) or {}),
                "project": {
                    "name": "demo",
                    "language": "python",
                    "type": "api",
                    "template": "fastapi",
                },
                "deploy": TARGETS,
            },
        )

        with self.app.state.db.session() as s:
            s.add(
                CiHost(
                    id="c1",
                    organization_id=self.org["id"],
                    kind="jenkins",
                    name="ci",
                    base_url="https://ci.example.com",
                    username="bot",
                    token_encrypted=self.app.state.sealer.seal("secret-token"),
                )
            )
            app = s.get(App, "a1")
            app.ci_host_id = "c1"
            app.ci_job = "team/demo/main"
            s.add(
                Deployment(
                    id="d-dev",
                    app_id="a1",
                    target="web",
                    kind="dokploy",
                    stage="dev",
                    version="1.1.0",
                    status="failure",
                    executor="platform",
                    external_ref="dev-1",
                    started_at=datetime(2026, 11, 3),
                    error="boom secret-token",
                )
            )

    def get(self, url: str = BASE, accept: str | None = None):
        headers = {**self.h(), **({"Accept": accept} if accept else {})}

        return self.client.get(url, headers=headers)

    def test_markdown_brief_of_the_app(self):
        self.prepared()

        res = self.get()
        text = res.text

        self.assertEqual(res.status_code, 200, text)
        self.assertTrue(res.headers["content-type"].startswith("text/markdown"))
        self.assertIn("# Work on demo", text)
        self.assertIn("## App overview", text)
        self.assertIn("Integration branch", text)
        self.assertIn("language `python`, type `api`, template `fastapi`", text)
        self.assertIn("Scope `prod` (web, criticality high): runs `v1.0.0`", text)
        self.assertIn("nothing deployed with success yet", text)
        self.assertIn("Deploy target `web`: kind `dokploy`", text)
        self.assertIn("Runner: `jenkins`, job `team/demo/main`", text)
        self.assertIn("Open: 2 vulnerabilities (1 critical, 1 high)", text)
        self.assertIn("`v1.0.0`", text.split("## Recent releases")[1])
        self.assertIn("`1.1.0` to `dev`: failure", text)
        self.assertIn("## Git-flow rules", text)
        self.assertIn("## Where to start", text)
        self.assertIn("`start_branch`", text)
        self.assertNotIn("secret-token", text)
        self.assertNotIn("ci.example.com", text)

    def test_json_when_accepted(self):
        self.prepared()

        body = self.get(accept="application/json").json()

        self.assertEqual(set(body), {"markdown"})
        self.assertIn("## Goal", body["markdown"])

    def test_an_app_with_nothing_yet_says_so(self):
        text = self.get().text

        self.assertIn("The app declares no scope and no deploy target", text)
        self.assertIn("Runner: `github_actions`.", text)
        self.assertIn("Never scanned.", text)
        self.assertIn("No release yet.", text)
        self.assertIn("No deployment yet.", text)

    def test_a_viewer_reads_and_what_is_out_of_reach_is_not_found(self):
        from app.core.db.models import Member

        with self.app.state.db.session() as s:
            s.query(Member).update({"role": "viewer"})

        self.assertEqual(self.get().status_code, 200)
        self.assertEqual(
            self.get("/api/v1/projects/p1/apps/nope/context-prompt").status_code, 404
        )
        self.assertEqual(
            self.get("/api/v1/projects/nope/apps/a1/context-prompt").status_code, 404
        )
        self.assertEqual(self.client.get(BASE).status_code, 401)

    def test_the_brief_names_only_registered_tools(self):
        from app.api.dependencies.services import get_app_context  # noqa: F401
        from app.core.db.models import App, Project
        from app.schemas.ci import CiLink
        from app.services.app_brief import ContextPrompt

        self.prepared()

        with self.app.state.db.session() as s:
            builder = ContextPrompt(s)
            builder.build(
                s.get(Project, "p1"), s.get(App, "a1"), {}, [], CiLink(kind="none")
            )

        self.assertIn("start_branch", builder.tools)
        self.assertToolsExist(builder.tools)


if __name__ == "__main__":
    unittest.main()
