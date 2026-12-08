"""The rollback brief of a deploy target: what runs, what ran before, what going back undoes and the platform's steps."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta

from tests.support import seat_everywhere
from tests.test_access import GateCase
from tests.test_briefs import ToolsExist

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

TARGETS = {
    "targets": [
        {"name": "lambda", "kind": "aws/lambda", "stages": ["dev", "prod"]},
        {"name": "site", "kind": "aws/lambda", "stages": ["prod"]},
        {
            "name": "pypi",
            "kind": "pypi",
            "run_by": "github_actions",
            "workflow": "publish.yml",
            "observe": True,
            "package": "demo",
        },
    ]
}
START = datetime(2026, 11, 1, 10, 0)


class Changed:
    def __init__(self, files):
        self.files = files
        self.asked = []

    def changed_files(self, repo, base, head):
        self.asked.append((repo, base, head))

        return self.files


@unittest.skipUnless(TestClient, "fastapi is not installed")
class RollbackPromptTest(GateCase, ToolsExist):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore

        self.registry_id = self.register()
        ConfigStore(self.app.state.db).set(
            self.registry_id, {"project": {"name": "demo"}, "deploy": TARGETS}
        )
        self.scopes("dev", "prod")
        self.base = "/api/v1/projects/p1/apps/a1/deploy-targets"

    def deployments(self, *rows, target="lambda", stage="prod"):
        from app.core.db.models import Deployment, Release

        with self.app.state.db.session() as s:
            for n, (version, status, notes) in enumerate(rows):
                release = (
                    s.query(Release).filter_by(app_id="a1", tag=f"v{version}").first()
                )

                if release is None:
                    release = Release(
                        id=f"r-{version}",
                        app_id="a1",
                        tag=f"v{version}",
                        component="",
                        version=version,
                        body=notes,
                        prerelease="-" in version,
                        draft=False,
                        source="github",
                    )
                    s.add(release)
                at = START + timedelta(hours=n)
                s.add(
                    Deployment(
                        id=f"d-{target}-{stage}-{n}",
                        app_id="a1",
                        target=target,
                        kind="aws/lambda",
                        stage=stage,
                        version=version,
                        release_id=release.id,
                        status=status,
                        executor="platform",
                        external_ref=f"job-{n}",
                        actor="Ana",
                        error="boom token ghp_" + "a" * 36
                        if status == "failure"
                        else None,
                        started_at=at,
                        finished_at=at,
                        synced_at=at,
                    )
                )

    def reader(self, files):
        from app.services.deployments import rollback_prompt

        fake = Changed(files)
        self.patch(rollback_prompt, "host_reader", lambda credentials, repo: fake)

        return fake

    def build(self, target="lambda", stage="prod"):
        from app.core.db.models import App
        from app.repositories.configuration.config_store import ConfigStore
        from app.repositories.workspace.source import get_registry
        from app.services.deployments.rollback_prompt import RollbackPrompt
        from app.services.workspace.app_context import AppContext

        with self.app.state.db.session() as s:
            builder = RollbackPrompt(
                s,
                self.app.state.sealer,
                AppContext(get_registry(), ConfigStore(self.app.state.db)),
            )
            text = builder.build(self.org["id"], s.get(App, "a1"), target, stage)

        return text, builder.tools

    def test_the_brief_rolls_back_to_the_previous_success(self):
        self.deployments(
            ("1.2.0", "verified", "Initial"),
            ("1.3.0", "verified", "- Add alembic migration for orders\n- Faster pages"),
            ("1.4.0", "verified", "- New dashboard"),
            ("1.5.0", "failure", None),
        )
        fake = self.reader(["app/main.py", "alembic/versions/0042_orders.py"])

        text, tools = self.build()

        self.assertIn("# Roll back `lambda` in `prod` of demo", text)
        self.assertIn("Put `v1.3.0` back on deploy target `lambda`", text)
        self.assertIn("replacing `v1.4.0`", text)
        self.assertIn("| `v1.3.0` | verified |", text)
        self.assertIn("rollback target", text)
        self.assertIn("| `v1.2.0` | verified |", text)
        self.assertIn("takes away 1 release: `v1.4.0`", text)
        self.assertIn("- `alembic/versions/0042_orders.py`", text)
        self.assertNotIn("app/main.py", text)
        self.assertIn("Schema ahead of the code", text)
        self.assertIn("Newest attempt: `1.5.0`, `failure`", text)
        self.assertIn("boom token ****", text)
        self.assertNotIn("ghp_", text)
        self.assertNotIn("`site`", text)
        self.assertNotIn("go back too", text)
        self.assertIn(
            "`target=lambda`, `stage=prod`, `version=v1.3.0`, `dry_run=true`", text
        )
        self.assertIn("criticality `high`", text)
        self.assertEqual(fake.asked[0][1:], ("v1.3.0", "v1.4.0"))
        self.assertNotIn("has no rollback command", text)
        self.assertTrue(
            {"deployments_rollback", "releases_readiness", "deployments_list"} <= tools
        )
        self.assertToolsExist(tools)

    def test_migrations_the_host_cannot_list_are_not_detectable(self):
        self.deployments(
            ("1.0.0", "success", None),
            ("1.1.0", "verified", "Moves the database schema"),
        )
        self.reader(None)

        text, tools = self.build()

        self.assertIn("Not detectable from the platform's data", text)
        self.assertIn("git diff --name-status v1.0.0 v1.1.0 --", text)
        self.assertIn("Migrations unknown", text)
        self.assertIn("- `v1.1.0`: Moves the database schema", text)
        self.assertIn("never verified at the destination", text)
        self.assertToolsExist(tools)

    def test_nothing_earlier_means_nothing_to_roll_back_to(self):
        self.deployments(("1.0.0", "verified", None))

        text, tools = self.build()

        self.assertIn("nothing to roll back to", text)
        self.assertNotIn("dry_run=true", text)
        self.assertToolsExist(tools)

    def test_an_observed_target_is_rolled_back_by_its_pipeline(self):
        self.deployments(
            ("1.0.0", "verified", None),
            ("1.1.0", "verified", None),
            target="pypi",
            stage=None,
        )
        self.reader([])

        text, tools = self.build("pypi", None)

        self.assertIn("run by github_actions (workflow `publish.yml`)", text)
        self.assertIn("`deployments_rollback` does not move it", text)
        self.assertIn("`pipelines_run`", text)
        self.assertNotIn("`dry_run=true`", text)
        self.assertNotIn("Other targets", text)
        self.assertIn("lists no file under a migrations directory", text)
        self.assertToolsExist(tools)

    def test_the_route_answers_markdown_or_json_with_the_read_permission(self):
        self.deployments(("1.0.0", "verified", None), ("1.1.0", "verified", None))
        self.reader([])

        with self.app.state.db.session() as s:
            seat_everywhere(s, "viewer")

        res = self.client.get(
            f"{self.base}/lambda/rollback-prompt?stage=prod", headers=self.h()
        )
        self.assertEqual(res.status_code, 200, res.text)
        self.assertTrue(res.headers["content-type"].startswith("text/markdown"))
        self.assertIn("Put `v1.0.0` back", res.text)

        body = self.client.get(
            f"{self.base}/lambda/rollback-prompt",
            params={"stage": "prod"},
            headers={**self.h(), "Accept": "application/json"},
        ).json()
        self.assertIn("Put `v1.0.0` back", body["markdown"])

        for url in (
            f"{self.base}/nope/rollback-prompt",
            "/api/v1/projects/p1/apps/nope/deploy-targets/lambda/rollback-prompt",
            "/api/v1/projects/nope/apps/a1/deploy-targets/lambda/rollback-prompt",
        ):
            self.assertEqual(
                self.client.get(url, headers=self.h()).status_code, 404, url
            )
