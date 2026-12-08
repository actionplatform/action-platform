"""action_platform.cli.commands.deploy — `--app` names the platform app, so a command gives the same answer from any directory."""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

import typer
from rich.console import Console

from action_platform.cli.commands import deploy
from action_platform.core.context import Check
from action_platform.core.exception import (
    ActionPlatformError,
    CIServerMissing,
    DeployError,
)
from action_platform.remote import client
from tests.support import TempCase, git, repo_with_origin

APPS = [{"id": "r1", "name": "orders", "url": "https://github.com/acme/orders.git"}]
PROJECTS = [
    {
        "id": "p1",
        "name": "Shop",
        "slug": "shop",
        "apps": [{"id": "d1", "name": "orders", "registry_id": "r1"}],
    }
]
READINESS = [
    {
        "stage": "prod",
        "status": "done",
        "verdict": "blocked",
        "checks": [
            {"id": "deploy.targets", "ok": False, "detail": "no target [x]"},
            {"id": "config", "ok": True, "detail": "platform.toml"},
        ],
    },
    {"stage": "dev", "status": "done", "verdict": "ok", "checks": []},
]
DIAGNOSIS = [
    {"target": "amplify-prod", "ok": True, "status": "live", "details": {}},
    {"target": "worker", "ok": False, "status": "down", "details": {}},
]


class DeployAppTest(TempCase):
    def setUp(self):
        super().setUp()
        self.calls: list[tuple[str, str, object]] = []
        self.projects: list[dict] = PROJECTS
        self.console = Console(record=True, width=200)
        self.patch(deploy, "console", self.console)
        self.patch(deploy, "_tool", self.no_local_run)
        self.elsewhere = self.tmp_path / "elsewhere"
        self.elsewhere.mkdir()
        self.chdir(self.elsewhere)

        def fake_request(method, url, body=None, token=None, **kwargs):
            self.calls.append((method, url, body))
            path = url.split("?")[0]

            if path.endswith("/apps"):
                return APPS

            if path.endswith("/projects"):
                return self.projects

            if path.endswith("/readiness"):
                return READINESS

            if path.endswith("/diagnose"):
                return DIAGNOSIS

            return [{"target": "amplify-prod", "ok": True, "version": "0.96.0"}]

        self.patch(client, "_request", fake_request)

    def no_local_run(self):
        raise AssertionError("ran on this machine")

    def chdir(self, path: Path) -> None:
        previous = Path.cwd()
        os.chdir(path)
        self.addCleanup(os.chdir, previous)

    def login(self) -> None:
        self.setenv("AP_SERVER", "https://p.example")
        self.setenv("AP_TOKEN", "tok")

    def ship(self, app: str | None) -> tuple[str, str, object]:
        deploy.run(
            target=None,
            stage="prod",
            dry_run=True,
            version="0.96.0",
            reason=None,
            app=app,
            skip_gate=None,
        )

        return self.calls[-1]

    def test_deploy_with_app_reaches_the_platform_outside_any_checkout(self):
        self.login()

        method, url, body = self.ship("orders")

        self.assertEqual(method, "POST")
        self.assertTrue(url.endswith("/projects/-/apps/r1/deploy"))
        self.assertEqual(body["version"], "0.96.0")
        self.assertIn("amplify-prod ok 0.96.0", self.console.export_text())

    def test_deploy_in_the_checkout_and_elsewhere_with_app_sends_the_same_request(
        self,
    ):
        self.login()
        checkout = repo_with_origin(self.tmp_path)
        git(checkout, "remote", "set-url", "origin", APPS[0]["url"])
        self.chdir(checkout)
        inside = self.ship(None)
        self.chdir(self.elsewhere)

        outside = self.ship("r1")

        self.assertEqual(inside, outside)

    def test_an_unknown_app_is_a_readable_error(self):
        self.login()

        with self.assertRaisesRegex(ActionPlatformError, "no app 'nope': .* on "):
            self.ship("nope")

    def test_app_without_a_login_asks_for_one(self):
        with self.assertRaisesRegex(ActionPlatformError, "not logged in"):
            self.ship("orders")

        self.assertEqual(self.calls, [])

    def test_a_local_run_without_app_context_names_the_missing_context(self):
        def refuses(**kwargs):
            raise CIServerMissing("amplify-prod", "jenkins")

        self.patch(deploy, "_tool", lambda: SimpleNamespace(deploy=refuses))

        with self.assertRaises(DeployError) as caught:
            self.ship(None)

        message = str(caught.exception)
        self.assertIn("amplify-prod is run by jenkins", message)
        self.assertIn(f"no platform app is in context at {self.elsewhere}", message)
        self.assertIn("--app <id or name>", message)

    def test_readiness_with_app_reads_what_the_platform_recorded(self):
        self.login()

        with self.assertRaises(typer.Exit):
            deploy.readiness(target=None, stage="prod", version="0.96.0", app="orders")

        out = self.console.export_text()
        self.assertTrue(
            self.calls[-1][1].endswith(
                "/projects/p1/apps/d1/releases/v0.96.0/readiness"
            )
        )
        self.assertIn("fail deploy.targets no target [x]", out)
        self.assertIn("prod: not deployable (1 blocking)", out)
        self.assertNotIn("dev:", out)

    def test_readiness_with_app_of_a_ready_scope_passes(self):
        self.login()

        deploy.readiness(target=None, stage="dev", version="0.96.0", app="orders")

        self.assertIn("dev: deployable", self.console.export_text())

    def test_readiness_with_app_names_the_release(self):
        self.login()

        with self.assertRaisesRegex(ActionPlatformError, "--version"):
            deploy.readiness(target=None, stage="prod", version=None, app="orders")

    def test_diagnose_with_app_asks_the_platform(self):
        self.login()

        deploy.diagnose(target="amplify-prod", stage="prod", app="orders")

        out = self.console.export_text()
        self.assertTrue(self.calls[-1][1].split("?")[0].endswith("/apps/r1/diagnose"))
        self.assertIn("amplify-prod ok live", out)
        self.assertNotIn("worker", out)

    def test_an_id_wins_over_a_name_another_app_carries(self):
        self.login()
        self.projects = PROJECTS + [
            {
                "id": "p2",
                "name": "Other",
                "slug": "other",
                "apps": [{"id": "d2", "name": "r1", "registry_id": "r2"}],
            }
        ]

        _, url, _ = self.ship("r1")

        self.assertTrue(url.endswith("/projects/-/apps/r1/deploy"))

    def test_a_name_two_apps_share_lists_them_and_ships_nothing(self):
        self.login()
        self.projects = PROJECTS + [
            {
                "id": "p2",
                "name": "Other",
                "slug": "other",
                "apps": [{"id": "d2", "name": "orders", "registry_id": "r2"}],
            }
        ]

        with self.assertRaisesRegex(
            ActionPlatformError,
            "2 apps are named 'orders'.*pass one id: r1 \\(Shop\\), r2 \\(Other\\)",
        ):
            self.ship("orders")

        self.assertFalse(any(method == "POST" for method, _, _ in self.calls))

    def test_readiness_in_a_linked_checkout_without_a_tag_runs_here(self):
        self.login()
        checkout = repo_with_origin(self.tmp_path)
        git(checkout, "remote", "set-url", "origin", APPS[0]["url"])
        self.chdir(checkout)
        tool = SimpleNamespace(
            check_readiness=lambda stage, version=None, target=None: [
                Check("config", True, "platform.toml", level="static")
            ]
        )
        self.patch(deploy, "_tool", lambda: tool)

        deploy.readiness(target=None, stage="dev", version=None, app=None)

        self.assertIn("dev: deployable", self.console.export_text())
        self.assertFalse(any("/readiness" in url for _, url, _ in self.calls))
