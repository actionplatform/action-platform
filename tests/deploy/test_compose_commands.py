"""deploy/compose_commands.py — every command a compose runs on an image parses on that image."""

import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

DEPLOY = Path(__file__).resolve().parents[2] / "deploy"
SPEC = importlib.util.spec_from_file_location(
    "compose_commands", DEPLOY / "compose_commands.py"
)
compose_commands = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(compose_commands)

COMPOSE = """services:
  ap-migrate:
    image: ${AP_IMAGE_API:?set it}
    command: ["action-platform-api", "db", "migrate"]

  ap-worker:
    image: ${AP_IMAGE_WORKER:?set it}
    command: ["action-platform-api", "worker", "--concurrency", "${AP_WORKER_CONCURRENCY:-4}", "--exclude-kinds", "sync"]
    healthcheck:
      test: ["CMD", "action-platform-api", "worker", "--check", "--name", "worker"]

  ap-postgres:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready"]

volumes:
  pgdata:
"""


class ComposeCommandsTest(unittest.TestCase):
    def test_finds_the_commands_of_the_services_on_the_image(self):
        self.assertEqual(
            compose_commands.commands(COMPOSE, "AP_IMAGE_WORKER"),
            [
                (
                    "ap-worker",
                    [
                        "action-platform-api",
                        "worker",
                        "--concurrency",
                        "4",
                        "--exclude-kinds",
                        "sync",
                    ],
                ),
                (
                    "ap-worker",
                    ["action-platform-api", "worker", "--check", "--name", "worker"],
                ),
            ],
        )
        self.assertEqual(
            compose_commands.commands(COMPOSE, "AP_IMAGE_API"),
            [("ap-migrate", ["action-platform-api", "db", "migrate"])],
        )

    def test_the_shipped_compose_files_run_commands_on_both_api_images(self):
        for name in ("docker-compose.yml", "dokploy/docker-compose.yml"):
            text = (DEPLOY / name).read_text(encoding="utf-8")

            for var in ("AP_IMAGE_API", "AP_IMAGE_WORKER"):
                self.assertTrue(compose_commands.commands(text, var), (name, var))

    def test_fails_when_the_image_refuses_an_option(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "compose.yml"
            path.write_text(COMPOSE, encoding="utf-8")

            def run(argv, **_):
                code = 2 if "--exclude-kinds" in argv else 0

                return subprocess.CompletedProcess(
                    argv, code, "", "No such option: --exclude-kinds"
                )

            with mock.patch.object(
                compose_commands.subprocess, "run", side_effect=run
            ) as docker:
                code = compose_commands.main(
                    ["AP_IMAGE_WORKER", "--image", "img:1", str(path)]
                )

            self.assertEqual(code, 1)
            self.assertEqual(
                docker.call_args_list[0].args[0][:4], ["docker", "run", "--rm", "img:1"]
            )
            self.assertEqual(docker.call_args_list[0].args[0][-1], "--help")

            with mock.patch.object(
                compose_commands.subprocess,
                "run",
                return_value=subprocess.CompletedProcess([], 0, "", ""),
            ):
                self.assertEqual(
                    compose_commands.main(
                        ["AP_IMAGE_WORKER", "--image", "img:1", str(path)]
                    ),
                    0,
                )

    def test_local_runs_the_installed_command_without_docker(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "compose.yml"
            path.write_text(COMPOSE, encoding="utf-8")

            with mock.patch.object(
                compose_commands.subprocess,
                "run",
                return_value=subprocess.CompletedProcess([], 0, "", ""),
            ) as run:
                code = compose_commands.main(["AP_IMAGE_API", "--local", str(path)])

        self.assertEqual(code, 0)
        self.assertEqual(
            run.call_args.args[0],
            ["action-platform-api", "db", "migrate", "--help"],
        )

    def test_needs_an_image_or_local(self):
        with self.assertRaises(SystemExit):
            compose_commands.main(["AP_IMAGE_API", "compose.yml"])


if __name__ == "__main__":
    unittest.main()
