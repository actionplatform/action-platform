"""The project context brief: apps, relations, what runs where, vulnerabilities, activity, the permission of reading the project and the tools it names."""

from __future__ import annotations

import unittest

from tests import test_security_api
from tests.test_briefs import ToolsExist
from tests.test_security_scan import SecurityCase

BASE = "/api/v1/projects/p1/context/prompt"


class ProjectContextTest(ToolsExist, SecurityCase):
    def prompt(self, path: str = BASE, accept: str = "text/markdown", token=None):
        return self.client.get(path, headers={**self.h(token), "Accept": accept})

    def prepared(self) -> None:
        from app.core.db.models import App
        from app.repositories.configuration.config_store import ConfigStore

        test_security_api.SecurityApiTest.prepared(self)
        store = ConfigStore(self.app.state.db)
        store.set(
            self.registry_id,
            {
                **(store.get(self.registry_id) or {}),
                "project": {"name": "demo", "type": "web", "language": "node"},
                "deploy": {
                    "targets": [
                        {"name": "docker", "kind": "dokploy", "stages": ["prod"]}
                    ]
                },
            },
        )

        with self.app.state.db.session() as s:
            s.add(App(id="a2", project_id="p1", registry_id="r2", name="worker"))

        store.set(
            "r2",
            {
                "project": {"name": "worker", "type": "worker", "language": "python"},
                "deploy": {
                    "targets": [
                        {"name": "docker", "kind": "dokploy", "stages": ["prod"]}
                    ]
                },
            },
        )

    def scopes_of(self, app_id: str, *names: str) -> None:
        from app.core.db.models import Scope

        with self.app.state.db.session() as s:
            for name in names:
                s.add(
                    Scope(
                        id=f"{app_id}-{name}",
                        app_id=app_id,
                        name=name,
                        kind="web",
                        criticality="high",
                    )
                )

    def test_every_section_from_the_platforms_data(self):
        self.prepared()
        self.scopes_of("a2", "prod")
        res = self.prompt()
        text = res.text

        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.headers["content-type"].startswith("text/markdown"))

        for heading in (
            "# Project Web: context",
            "## Goal",
            "## Context",
            "## Apps",
            "## How the apps relate",
            "## What runs where",
            "## Open vulnerabilities",
            "## Recent activity",
            "## Where to start",
            "## Rules you must follow",
            "## Final checklist",
        ):
            self.assertIn(heading, text)

        self.assertIn("2 apps in your reach", text)
        self.assertIn("### `demo`", text)
        self.assertIn("### `worker`", text)
        self.assertIn("Type and stack: type web · language node", text)
        self.assertIn("Type and stack: type worker · language python", text)
        self.assertIn("`docker` (dokploy, run by platform, scopes prod)", text)
        self.assertIn("Deploy target `dokploy` is shared by `demo`, `worker`", text)
        self.assertIn("Scope `prod` exists in `demo`, `worker`", text)
        self.assertIn("| `prod` | `demo` | 1.0.0 | `v1.0.0` |", text)
        self.assertIn("Never deployed: `worker`.", text)
        self.assertIn("`demo`: 1 critical, 1 high", text)
        self.assertIn("`worker`: never scanned.", text)
        self.assertIn("deployment", text.split("## Recent activity")[1])
        self.assertIn("Never commit directly to `develop`, `main`, `master`", text)
        self.assertIn("one pull request per app", text)

    def test_json_when_accepted(self):
        self.prepared()

        body = self.prompt(accept="application/json").json()

        self.assertEqual(set(body), {"markdown"})
        self.assertIn("## Apps", body["markdown"])

    def test_the_brief_names_only_registered_tools(self):
        from app.repositories.configuration.config_store import ConfigStore
        from app.services.projects.context_prompt import ProjectContext

        self.prepared()

        with self.app.state.db.session() as s:
            from app.core.db.models import App, Project

            builder = ProjectContext(s, ConfigStore(self.app.state.db))
            builder.build(s.get(Project, "p1"), [s.get(App, "a1")])

        self.assertIn("project_security", builder.tools)
        self.assertToolsExist(builder.tools)

    def test_only_the_apps_in_reach(self):
        self.prepared()
        res = self.client.post(
            "/api/auth/tokens",
            json={
                "scope": "read",
                "name": "t",
                "organization_id": self.org["id"],
                "project_id": "p1",
                "app_id": "a2",
            },
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 201, res.text)

        text = self.prompt(token=res.json()["token"]).text

        self.assertIn("1 app in your reach", text)
        self.assertIn("### `worker`", text)
        self.assertNotIn("demo", text)

    def test_viewers_read_it_and_an_unknown_project_is_not_found(self):
        from app.core.db.models import Member

        with self.app.state.db.session() as s:
            s.query(Member).update({"role": "viewer"})

        res = self.prompt()

        self.assertEqual(res.status_code, 200)
        self.assertIn("1 app in your reach", res.text)
        self.assertEqual(
            self.prompt("/api/v1/projects/nope/context/prompt").status_code, 404
        )

    def test_an_empty_project_says_so(self):
        from app.core.db.models import App

        with self.app.state.db.session() as s:
            s.query(App).delete()

        text = self.prompt().text

        self.assertIn("no app in your reach yet", text)
        self.assertIn("0 apps in your reach", text)

    def test_the_security_brief_is_untouched(self):
        self.prepared()

        self.assertEqual(
            self.prompt("/api/v1/projects/p1/security/prompt").status_code, 200
        )


if __name__ == "__main__":
    unittest.main()
