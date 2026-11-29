"""deploy/dokploy/deploy.py — a Dokploy compose service runs the compose of the api release it pins."""

import importlib.util
import io
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[2] / "deploy" / "dokploy" / "deploy.py"
SPEC = importlib.util.spec_from_file_location("dokploy_deploy", SCRIPT)
deploy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(deploy)

COMPOSE = (
    "name: action-platform\n\nservices:\n  ap-api:\n    image: ${AP_IMAGE_API}\n"
    "  ap-web:\n    image: ${AP_IMAGE_WEB}\n\nvolumes:\n  pgdata:\n"
)
ENV = (
    "PUBLIC_URL=https://example.com\n"
    "AP_IMAGE_API=actionplatformio/action-platform-api:0.55.2\n"
    "AP_IMAGE_WORKER=actionplatformio/action-platform-worker:0.55.2\n"
    "AP_IMAGE_WEB=actionplatformio/action-platform-web:0.50.0\n"
)


def service(**overrides):
    current = {
        "composeId": "c1",
        "sourceType": "git",
        "customGitUrl": "https://github.com/o/r.git",
        "customGitBranch": "master",
        "composePath": "deploy/docker-compose.dokploy.yml",
        "composeFile": "",
        "env": ENV,
        "domains": [{"host": "example.com", "serviceName": "ap-web"}],
    }
    current.update(overrides)

    return current


class Fake:
    def __init__(self, current):
        self.current = current
        self.calls = []

    def call(self, route, body=None):
        self.calls.append((route.split("?")[0], body))

        return self.current if route.startswith("compose.one") else None


class DeployTest(unittest.TestCase):
    def run_main(self, current, *args, compose=COMPOSE):
        fake = Fake(current)
        out, err = io.StringIO(), io.StringIO()

        with (
            mock.patch.object(deploy, "Dokploy", return_value=fake),
            mock.patch.object(deploy, "api_key", return_value="k"),
            mock.patch.object(deploy, "fetch_compose", return_value=compose) as fetch,
            mock.patch("sys.stdout", out),
            mock.patch("sys.stderr", err),
        ):
            code = deploy.main(["--host", "h", "--compose-id", "c1", *args])

        return code, fake.calls, fetch, out.getvalue() + err.getvalue()

    def test_pins_every_image_and_keeps_the_other_variables(self):
        env = deploy.pin(ENV, {"api": "0.62.0", "web": "0.55.0"})

        self.assertIn("PUBLIC_URL=https://example.com\n", env)
        self.assertIn("AP_IMAGE_API=actionplatformio/action-platform-api:0.62.0\n", env)
        self.assertIn(
            "AP_IMAGE_WORKER=actionplatformio/action-platform-worker:0.62.0\n", env
        )
        self.assertIn("AP_IMAGE_WEB=actionplatformio/action-platform-web:0.55.0\n", env)

    def test_adds_missing_pins_with_the_default_repository(self):
        env = deploy.pin("PUBLIC_URL=x\n", {"api": "1.0.0", "web": "2.0.0"})

        self.assertIn(
            "AP_IMAGE_WORKER=actionplatformio/action-platform-worker:1.0.0\n", env
        )
        self.assertIn("AP_IMAGE_WEB=actionplatformio/action-platform-web:2.0.0\n", env)

    def test_dry_run_reads_the_release_compose_and_changes_nothing(self):
        code, calls, fetch, output = self.run_main(service(), "--api", "0.62.0")

        self.assertEqual(code, 0)
        self.assertEqual([route for route, _ in calls], ["compose.one"])
        fetch.assert_called_once_with(deploy.REPO, "0.62.0")
        self.assertIn("raw docker-compose.dokploy.yml of api/v0.62.0", output)

    def test_apply_writes_the_compose_and_the_pins_together_then_deploys(self):
        code, calls, _, _ = self.run_main(
            service(), "--api", "0.62.0", "--web", "0.55.0", "--apply"
        )

        self.assertEqual(code, 0)
        self.assertEqual(
            [route for route, _ in calls],
            ["compose.one", "compose.update", "compose.deploy"],
        )
        update = calls[1][1]
        self.assertEqual(update["sourceType"], "raw")
        self.assertEqual(update["composeFile"], COMPOSE)
        self.assertFalse(update["autoDeploy"])
        self.assertIn(
            "AP_IMAGE_API=actionplatformio/action-platform-api:0.62.0", update["env"]
        )
        self.assertIn(
            "AP_IMAGE_WEB=actionplatformio/action-platform-web:0.55.0", update["env"]
        )

    def test_defaults_to_the_versions_pinned_now(self):
        _, _, fetch, _ = self.run_main(service())

        fetch.assert_called_once_with(deploy.REPO, "0.55.2")

    def test_refuses_without_a_version(self):
        code, calls, _, output = self.run_main(service(env="PUBLIC_URL=x\n"))

        self.assertEqual(code, 1)
        self.assertIn("pass --api", output)

    def test_refuses_when_a_domain_routes_to_a_service_the_compose_lacks(self):
        current = service(domains=[{"host": "example.com", "serviceName": "web"}])
        code, calls, _, output = self.run_main(current, "--apply")

        self.assertEqual(code, 1)
        self.assertNotIn("compose.update", [route for route, _ in calls])
        self.assertIn("'web'", output)

    def test_renamed_services_need_the_old_ones_stopped_first(self):
        current = service(
            sourceType="raw",
            composeFile="services:\n  api:\n    image: x\n  ap-web:\n    image: y\n",
        )
        code, calls, _, output = self.run_main(current, "--apply")

        self.assertEqual(code, 1)
        self.assertIn("--stop-first", output)
        self.assertEqual([route for route, _ in calls], ["compose.one"])

        code, calls, _, _ = self.run_main(current, "--apply", "--stop-first")

        self.assertEqual(code, 0)
        self.assertEqual(
            [route for route, _ in calls],
            ["compose.one", "compose.stop", "compose.update", "compose.deploy"],
        )


if __name__ == "__main__":
    unittest.main()
