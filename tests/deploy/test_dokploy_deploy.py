"""deploy/dokploy/deploy.py — a Dokploy compose service runs the compose of the api release it pins."""

import importlib.util
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[2] / "deploy" / "dokploy" / "deploy.py"
SPEC = importlib.util.spec_from_file_location("dokploy_deploy", SCRIPT)
deploy = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = deploy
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


DEPLOYED = COMPOSE.replace(
    "${AP_IMAGE_WEB}\n", "${AP_IMAGE_WEB}\n    pull_policy: always\n"
)


def service(**overrides):
    current = {
        "composeId": "c1",
        "sourceType": "git",
        "customGitUrl": "git@github.com:actionplatform/action-platform.git",
        "customGitBranch": "master",
        "composePath": "deploy/docker-compose.dokploy.yml",
        "composeFile": "",
        "env": ENV,
        "domains": [{"host": "example.com", "serviceName": "ap-web"}],
        "deployments": [{"deploymentId": "d0", "status": "done", "createdAt": "1"}],
    }
    current.update(overrides)

    return current


class Fake:
    def __init__(self, current, status="done"):
        self.current = current
        self.status = status
        self.calls = []

    def call(self, route, body=None):
        self.calls.append((route.split("?")[0], body))

        if not route.startswith("compose.one"):
            return None

        if "compose.deploy" not in [r for r, _ in self.calls]:
            return self.current

        finished = {
            "deploymentId": "d1",
            "status": self.status,
            "createdAt": "2",
            "logPath": "/logs/d1.log",
        }

        return {**self.current, "deployments": [*self.current["deployments"], finished]}


class DeployTest(unittest.TestCase):
    def run_main(self, current, *args, compose=COMPOSE, status="done"):
        fake = Fake(current, status)
        out, err = io.StringIO(), io.StringIO()

        def tracked(source, ref):
            return DEPLOYED if ref == "master" else compose

        with (
            mock.patch.object(deploy, "Dokploy", return_value=fake),
            mock.patch.object(deploy, "api_key", return_value="k"),
            mock.patch.object(deploy, "fetch_compose", return_value=compose) as fetch,
            mock.patch.object(deploy, "fetch_tracked", side_effect=tracked) as git,
            mock.patch.object(deploy.time, "sleep"),
            mock.patch("sys.stdout", out),
            mock.patch("sys.stderr", err),
        ):
            code = deploy.main(["--host", "h", "--compose-id", "c1", *args])

        self.fetch_tracked = git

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

    def test_dry_run_compares_the_compose_at_the_ref_and_at_the_tag(self):
        code, calls, fetch, output = self.run_main(service(), "--api", "0.62.0")

        self.assertEqual(code, 0)
        self.assertEqual([route for route, _ in calls], ["compose.one"])
        fetch.assert_called_once_with(deploy.REPO, "0.62.0")
        self.assertEqual(
            [c.args[1] for c in self.fetch_tracked.call_args_list],
            ["master", "api/v0.62.0"],
        )
        self.assertIn(
            "@master:deploy/docker-compose.dokploy.yml → git actionplatform/action-platform"
            "@api/v0.62.0:deploy/docker-compose.dokploy.yml",
            output,
        )
        self.assertIn("-    pull_policy: always", output)

    def test_git_source_moves_its_ref_to_the_tag_with_the_pins_then_deploys(self):
        code, calls, _, output = self.run_main(
            service(), "--api", "0.62.0", "--web", "0.55.0", "--apply"
        )

        self.assertEqual(code, 0, output)
        self.assertEqual(
            [route for route, _ in calls],
            ["compose.one", "compose.update", "compose.deploy", "compose.one"],
        )
        update = calls[1][1]
        self.assertEqual(update["customGitBranch"], "api/v0.62.0")
        self.assertNotIn("sourceType", update)
        self.assertNotIn("composeFile", update)
        self.assertFalse(update["autoDeploy"])
        self.assertIn(
            "AP_IMAGE_API=actionplatformio/action-platform-api:0.62.0", update["env"]
        )
        self.assertIn(
            "AP_IMAGE_WORKER=actionplatformio/action-platform-worker:0.62.0",
            update["env"],
        )
        self.assertIn(
            "AP_IMAGE_WEB=actionplatformio/action-platform-web:0.55.0", update["env"]
        )
        self.assertIn("deployed: api 0.62.0, web 0.55.0", output)

    def test_github_source_moves_its_branch_field(self):
        current = service(
            sourceType="github",
            owner="actionplatform",
            repository="action-platform",
            branch="master",
        )
        code, calls, _, _ = self.run_main(current, "--api", "0.62.0", "--apply")

        self.assertEqual(code, 0)
        self.assertEqual(calls[1][1]["branch"], "api/v0.62.0")

    def test_raw_source_gets_the_release_compose_with_the_pins(self):
        current = service(sourceType="raw", composeFile=COMPOSE)
        code, calls, fetch, _ = self.run_main(current, "--api", "0.62.0", "--apply")

        self.assertEqual(code, 0)
        self.fetch_tracked.assert_not_called()
        update = calls[1][1]
        self.assertEqual(update["sourceType"], "raw")
        self.assertEqual(update["composeFile"], COMPOSE)
        self.assertFalse(update["autoDeploy"])

    def test_a_failed_deploy_names_its_log(self):
        code, _, _, output = self.run_main(service(), "--apply", status="error")

        self.assertEqual(code, 1)
        self.assertIn("/logs/d1.log", output)

    def test_a_deploy_that_does_not_finish_in_time_fails(self):
        code, _, _, output = self.run_main(service(), "--apply", "--timeout", "0")

        self.assertEqual(code, 1)
        self.assertIn("did not finish in 0s", output)

    def test_refuses_a_git_source_of_another_repository(self):
        current = service(customGitUrl="https://github.com/acme/fork.git")
        code, calls, _, output = self.run_main(current, "--apply")

        self.assertEqual(code, 1)
        self.assertEqual([route for route, _ in calls], ["compose.one"])
        self.assertIn("acme/fork", output)

    def test_refuses_a_source_it_cannot_pin(self):
        code, _, _, output = self.run_main(service(sourceType="gitlab"), "--apply")

        self.assertEqual(code, 1)
        self.assertIn("'gitlab' is not supported", output)

    def test_reads_the_repository_of_ssh_and_https_urls(self):
        for url in (
            "git@github.com:actionplatform/action-platform.git",
            "https://github.com/actionplatform/action-platform",
            "ssh://git@github.com/actionplatform/action-platform.git/",
        ):
            self.assertEqual(deploy.repo_of_url(url), "actionplatform/action-platform")

    def test_the_core_image_tag_deploys_the_compose_of_its_release(self):
        code, calls, fetch, output = self.run_main(
            service(), "--api", "0.62.0-core", "--apply"
        )

        self.assertEqual(code, 0)
        fetch.assert_called_once_with(deploy.REPO, "0.62.0-core")
        self.assertEqual(calls[1][1]["customGitBranch"], "api/v0.62.0")
        self.assertIn(
            "AP_IMAGE_API=actionplatformio/action-platform-api:0.62.0-core",
            calls[1][1]["env"],
        )
        self.assertIn(
            "AP_IMAGE_WORKER=actionplatformio/action-platform-worker:0.62.0-core",
            calls[1][1]["env"],
        )

    def test_refuses_a_tag_that_is_not_a_version(self):
        code, _, _, output = self.run_main(service(), "--api", "0.62.0-plugins")

        self.assertEqual(code, 1)
        self.assertIn("pass --api", output)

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
            [
                "compose.one",
                "compose.stop",
                "compose.update",
                "compose.deploy",
                "compose.one",
            ],
        )


if __name__ == "__main__":
    unittest.main()
