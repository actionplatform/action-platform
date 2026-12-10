"""action_platform.cli.commands.deploy — the commands that read the hosted platform print its typed answers."""

from __future__ import annotations

from rich.console import Console

from action_platform.cli.commands import deploy, jobs
from action_platform.core.exception import ActionPlatformError
from action_platform.remote import client
from action_platform.remote.link import Link
from tests.support import TempCase

PROJECTS = [
    {
        "id": "p1",
        "name": "Shop",
        "slug": "shop",
        "apps": [{"id": "d1", "name": "orders", "registry_id": "r1"}],
    }
]
DEPLOYMENTS = {
    "targets": [
        {"name": "web", "kind": "docker", "run_by": "platform", "workflow": "ci.yml"}
    ],
    "deployments": [
        {
            "id": "x1",
            "target": "web",
            "kind": "docker",
            "stage": "prod",
            "version": "1.2.0",
            "status": "verified",
            "executor": "platform",
            "finished_at": "2026-09-01",
        }
    ],
    "error": "jenkins unreachable",
}
LOGS = {
    "lines": [{"seq": 1, "at": "2026-09-01T00:00:00", "line": "built"}],
    "next": 2,
    "status": "done",
    "finished": True,
}


class DeployRemoteTest(TempCase):
    def setUp(self):
        super().setUp()
        self.calls: list[tuple[str, str, object]] = []
        self.console = Console(record=True, width=200)
        self.patch(deploy, "console", self.console)
        self.patch(jobs, "console", self.console)
        self.patch(
            client.Remote,
            "from_credentials",
            classmethod(lambda cls, server=None: cls("https://p.example", "tok")),
        )

        def fake_request(method, url, body=None, token=None, **kwargs):
            self.calls.append((method, url, body))
            path = url.split("?")[0]

            if path.endswith("/projects"):
                return PROJECTS

            if path.endswith("/logs"):
                return LOGS

            if method == "POST" and path.endswith("/deployments"):
                return {**DEPLOYMENTS["deployments"][0], "version": body["version"]}

            return DEPLOYMENTS

        self.patch(client, "_request", fake_request)

    def test_deployments_prints_targets_and_what_arrived(self):
        deploy.deployments(app="orders", sync=False, limit=10, stage=None, target=None)

        out = self.console.export_text()
        self.assertIn("web docker · platform · ci.yml", out)
        self.assertIn("web 1.2.0 prod  verified  platform  2026-09-01", out)
        self.assertIn("jenkins unreachable", out)
        self.assertTrue(
            self.calls[-1][1].endswith("/projects/p1/apps/d1/deployments?limit=10")
        )

    def test_record_sends_the_app_of_its_project(self):
        deploy.record(
            target="web", version="1.3.0", stage=None, url=None, failed=False, app="r1"
        )

        method, url, body = self.calls[-1]
        self.assertEqual(method, "POST")
        self.assertTrue(url.endswith("/projects/p1/apps/d1/deployments"))
        self.assertIn("recorded web 1.3.0 verified", self.console.export_text())

    def test_logs_prints_each_line_and_the_status(self):
        jobs.logs(job="j1", follow=False)

        out = self.console.export_text()
        self.assertIn("built", out)
        self.assertIn("job done", out)

    def test_unknown_app_is_a_readable_error(self):
        with self.assertRaisesRegex(ActionPlatformError, "no app 'nope'"):
            deploy.deployments(
                app="nope", sync=False, limit=10, stage=None, target=None
            )


class SkipGateTest(TempCase):
    def setUp(self):
        super().setUp()
        self.calls: list[tuple[str, str, object]] = []
        self.console = Console(record=True, width=200)
        self.patch(deploy, "console", self.console)
        self.patch(
            client.Remote,
            "from_credentials",
            classmethod(lambda cls, server=None: cls("https://p.example", "tok")),
        )

        def fake_request(method, url, body=None, token=None, **kwargs):
            self.calls.append((method, url, body))

            return [
                {
                    "target": "pypi",
                    "ok": False,
                    "version": "1.2.0",
                    "error": "gate integration failed",
                    "failure": "gate",
                }
            ]

        self.patch(client, "_request", fake_request)
        remote = client.Remote("https://p.example", "tok")
        app = type("App", (), {"id": "r1"})()
        self.patch(deploy, "resolve", lambda path, ref: Link(remote, app, "main"))

    def run_deploy(self, **options):
        deploy.run(
            target=None,
            stage="prod",
            dry_run=True,
            version="1.2.0",
            app=None,
            **options,
        )

    def test_a_skipped_gate_needs_a_reason(self):
        with self.assertRaisesRegex(ActionPlatformError, "--skip-gate needs --reason"):
            self.run_deploy(reason=None, skip_gate=["integration"])

        self.assertEqual(self.calls, [])

    def test_the_skipped_gates_and_the_reason_reach_the_platform(self):
        with self.assertRaisesRegex(ActionPlatformError, "gate integration failed"):
            self.run_deploy(reason="partner API down", skip_gate=["integration"])

        method, url, body = self.calls[-1]

        self.assertTrue(url.endswith("/projects/-/apps/r1/deploy"))
        self.assertEqual(body["skip_gates"], ["integration"])
        self.assertEqual(body["reason"], "partner API down")
        self.assertIn("pypi failed (gate) 1.2.0", self.console.export_text())
