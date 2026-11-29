"""Where the agent's commands run: a process with no worker variable, killed with its children on timeout; a container of the build image with only the checkout copied in, offline unless the command installs, removed afterwards."""

from __future__ import annotations

import io
import os
import subprocess
import sys
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from action_platform.core.exception import ActionPlatformError
from app.services.ai_fix.sandbox import (
    ContainerSandbox,
    Limits,
    ProcessSandbox,
    SandboxConfig,
    image_of,
    open_sandbox,
)


def tar_of(files: dict[str, str]) -> bytes:
    data = io.BytesIO()

    with tarfile.open(fileobj=data, mode="w") as archive:
        for name, text in files.items():
            body = text.encode("utf-8")
            info = tarfile.TarInfo(name)
            info.size = len(body)
            archive.addfile(info, io.BytesIO(body))

    return data.getvalue()


class Docker:
    """The docker CLI as the test sees it: every call recorded, `exec` answered from a script, the checkout read back as a tar."""

    def __init__(self, back: dict[str, str] | None = None) -> None:
        self.calls: list[list[str]] = []
        self.envs: list[dict[str, str]] = []
        self.back = back or {}

    def __call__(
        self, argv, env=None, capture_output=True, input=None, timeout=None, check=False
    ):
        self.calls.append(list(argv))
        self.envs.append(dict(env or {}))
        args = argv[1:]

        if args[0] == "exec" and "tar" in args:
            return subprocess.CompletedProcess(argv, 0, tar_of(self.back), b"")

        if args[0] == "exec" and args[-1] == "slow":
            raise subprocess.TimeoutExpired(argv, timeout)

        return subprocess.CompletedProcess(argv, 0, b"ok\n", b"")

    def verbs(self) -> list[str]:
        return [c[1] for c in self.calls]


class ConfigTest(unittest.TestCase):
    def test_container_is_the_default_and_process_is_chosen_explicitly(self):
        self.assertEqual(SandboxConfig.from_env({}).kind, "container")
        self.assertEqual(
            SandboxConfig.from_env({"AP_AI_SANDBOX": "process"}).kind, "process"
        )

        with self.assertRaises(ActionPlatformError):
            SandboxConfig.from_env({"AP_AI_SANDBOX": "vm"})

    def test_the_build_image_follows_the_language(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "platform.toml").write_text(
                '[project]\nlanguage = "kotlin"\n', encoding="utf-8"
            )

            self.assertEqual(image_of(root), "ghcr.io/actionplatform/build-java:latest")

            (root / "platform.toml").write_text(
                '[project]\nname = "x"\n', encoding="utf-8"
            )

            with self.assertRaises(ActionPlatformError):
                image_of(root)


class ContainerTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        self.root.mkdir()
        self.docker = Docker(
            {"./package-lock.json": "{}\n", "./node_modules/x.js": "x"}
        )
        self.box = ContainerSandbox(
            self.root,
            Path(tmp.name) / "box",
            "ghcr.io/actionplatform/build-node:latest",
            SandboxConfig(docker_host="tcp://sandbox:2375", limits=Limits(seconds=60)),
            run=self.docker,
        )

    def test_the_container_has_limits_no_capabilities_and_no_worker_variable(self):
        create = self.docker.calls[0]

        self.assertEqual(create[:3], ["docker", "run", "-d"])
        for flag, value in (
            ("--cpus", "2.0"),
            ("--memory", "4096m"),
            ("--pids-limit", "512"),
            ("--cap-drop", "ALL"),
            ("--security-opt", "no-new-privileges"),
            ("--network", "bridge"),
        ):
            self.assertEqual(create[create.index(flag) + 1], value)
        self.assertNotIn("-v", create)
        self.assertNotIn("--volume", create)
        self.assertEqual(
            [create[i + 1] for i, a in enumerate(create) if a == "--env"],
            ["HOME=/tmp", "CI=true"],
        )
        self.assertEqual(set(self.docker.envs[0]) - {"PATH", "HOME"}, {"DOCKER_HOST"})

    def test_offline_commands_run_disconnected_and_install_reconnects(self):
        self.box.run(["ap-build", "test"])
        self.box.run(["ap-build", "install"], network=True)

        verbs = [" ".join(c[1:3]) for c in self.docker.calls]

        self.assertIn("network disconnect", verbs)
        self.assertLess(
            verbs.index("network disconnect"), verbs.index("network connect")
        )

    def test_the_checkout_goes_in_and_changes_come_back_without_dependencies(self):
        done = self.box.run(["ap-build", "install"], network=True, cwd="web")
        exec_call = next(
            c for c in self.docker.calls if c[1] == "exec" and "ap-build" in c
        )

        self.assertTrue(done.ok)
        self.assertIn(
            ["docker", "cp", "-a", f"{self.root}/.", f"{self.box.name}:/tmp/w"],
            self.docker.calls,
        )
        self.assertEqual(exec_call[exec_call.index("--workdir") + 1], "/tmp/w/web")
        tar = next(c for c in self.docker.calls if "tar" in c)
        self.assertIn("--exclude=node_modules", tar)
        self.assertIn("--exclude=.git", tar)
        self.assertTrue((self.root / "package-lock.json").exists())

    def test_a_timeout_restarts_the_container(self):
        done = self.box.run(["sh", "slow"])

        self.assertTrue(done.timed_out)
        self.assertIn("restart", self.docker.verbs())

    def test_close_removes_the_container(self):
        self.box.close()

        self.assertEqual(self.docker.calls[-1][:3], ["docker", "rm", "-f"])

    def test_without_a_docker_cli_the_run_is_refused(self):
        def missing(*args, **kwargs):
            raise FileNotFoundError("docker")

        with self.assertRaises(ActionPlatformError) as raised:
            ContainerSandbox(self.root, self.root.parent / "b", "img", run=missing)

        self.assertIn("no docker CLI", str(raised.exception))


@unittest.skipIf(sys.platform == "win32", "process limits are POSIX")
class ProcessTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        self.root.mkdir()
        self.box = ProcessSandbox(self.root, Path(tmp.name) / "box", Limits(seconds=5))

    def test_no_worker_variable_reaches_a_command(self):
        script = "import os; print(sorted(k for k in os.environ if k.startswith(('AP_', 'GITHUB', 'AWS'))))"

        with mock.patch.dict(os.environ, {"AP_DB_PASSWORD": "p", "GITHUB_TOKEN": "t"}):
            done = self.box.run([sys.executable, "-c", script])

        self.assertEqual(done.stdout.strip(), "[]")
        self.assertIn(
            "box/home",
            self.box.run(
                [sys.executable, "-c", "import os; print(os.environ['HOME'])"]
            ).stdout,
        )

    def test_a_command_past_its_time_is_killed_with_its_children(self):
        done = self.box.run(
            [sys.executable, "-c", "import time; time.sleep(30)"], timeout=1
        )

        self.assertTrue(done.timed_out)
        self.assertLess(done.seconds, 10)

    def test_a_missing_program_is_an_exit_code_not_a_crash(self):
        self.assertEqual(self.box.run(["no-such-program-ap"]).code, 127)

    def test_it_says_it_does_not_isolate_the_network(self):
        self.assertIn("no network", self.box.isolation)
        self.assertIsInstance(
            open_sandbox(
                self.root, self.root.parent / "b", SandboxConfig(kind="process")
            ),
            ProcessSandbox,
        )
