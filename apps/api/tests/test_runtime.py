from __future__ import annotations

import unittest
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import tomllib

from action_platform.abc.deploy_target import DeployTarget
from action_platform.core.language_runtime import RuntimeVersion
from tests.test_change_runs import ChangeRunCase, TestClient

RUNTIME = "/api/v1/projects/p1/apps/a1/runtime"
FAR = date(2099, 1, 1)


class Lambda(DeployTarget):
    name = "aws/lambda"

    @classmethod
    def runtimes(cls, language: str) -> list[RuntimeVersion] | None:
        return [
            RuntimeVersion("python3.12", "python", "Python 3.12", FAR),
            RuntimeVersion("python3.13", "python", "Python 3.13", FAR),
        ]

    @classmethod
    def pin_runtime(cls, root: Path, runtime: str) -> list[str]:
        (root / "template.yaml").write_text(f"Runtime: {runtime}\n", encoding="utf-8")

        return ["template.yaml"]

    def preflight(self, ctx):
        pass

    def deploy(self, ctx):
        raise NotImplementedError


class Head:
    def __init__(self, files: dict[str, str]) -> None:
        self.files = files

    def read_text(self, path: str) -> str | None:
        return self.files.get(path)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class RuntimeTest(ChangeRunCase):
    def setUp(self):
        from unittest import mock

        super().setUp()
        self.head: dict[str, str] = {".python-version": "3.13\n"}
        test = self

        class Files:
            def __init__(self, registry, credentials) -> None:
                pass

            @contextmanager
            def at_head(self, id):
                yield Head(test.head)

        for patcher in (
            mock.patch(
                "app.services.deploy_targets.runtime.provided",
                return_value={"aws/lambda": Lambda},
            ),
            mock.patch("app.services.deploy_targets.runtime.ReleaseFiles", Files),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def read(self) -> dict:
        res = self.client.get(RUNTIME, headers=self.h())
        self.assertEqual(res.status_code, 200, res.text)

        return res.json()

    def test_a_runtime_below_the_declared_version_is_a_mismatch(self):
        self.configure(language="python", runtime="python3.12")

        found = self.read()

        self.assertEqual(
            (found["language"], found["configured"], found["declared"]),
            ("python", "python3.12", "3.13"),
        )
        self.assertEqual(found["status"], "mismatch")
        self.assertEqual(
            [o["id"] for o in found["options"]], ["python3.12", "python3.13"]
        )
        target = found["targets"][0]
        self.assertEqual((target["kind"], target["status"]), ("aws/lambda", "mismatch"))
        self.assertIn("runtime.declared", [c["id"] for c in target["checks"]])

    def test_without_the_setting_the_status_is_unset(self):
        self.configure(language="python")

        found = self.read()

        self.assertEqual((found["status"], found["configured"]), ("unset", None))
        self.assertEqual(found["targets"][0]["checks"], [])

    def test_a_target_that_runs_any_leaves_the_choice_open(self):
        self.configs.set(
            self.registry_id,
            {
                "project": {
                    "name": "demo",
                    "language": "python",
                    "runtime": "python3.13",
                },
                "deploy": {"targets": [{"name": "docker", "kind": "docker"}]},
            },
        )

        found = self.read()

        self.assertIsNone(found["options"])
        self.assertIsNone(found["targets"][0]["supported"])
        self.assertEqual(found["status"], "ok")

    def test_a_change_runs_through_a_change_run_on_platform_toml_and_the_template(
        self,
    ):
        self.configure(language="python", runtime="python3.12")

        res = self.client.post(
            RUNTIME, json={"runtime": "python3.13", "mode": "manual"}, headers=self.h()
        )

        self.assertEqual(res.status_code, 202, res.text)
        run = res.json()
        self.assertEqual(run["title"], "Set the runtime to python3.13")
        self.assertEqual(run["mode"], "manual")
        self.assertEqual(set(run["files"]), {"platform.toml", "template.yaml"})
        self.assertEqual(
            self.configs.get(self.registry_id)["project"]["runtime"], "python3.13"
        )
        drafts = self.flow().registry.drafts.files(self.registry_id)
        self.assertEqual(
            tomllib.loads(drafts["platform.toml"])["project"]["runtime"], "python3.13"
        )
        self.assertEqual(drafts["template.yaml"], "Runtime: python3.13\n")

    def test_a_runtime_the_targets_do_not_run_is_refused(self):
        self.configure(language="python", runtime="python3.12")

        res = self.client.post(
            RUNTIME, json={"runtime": "python3.9", "mode": "manual"}, headers=self.h()
        )

        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn("python3.12, python3.13", res.text)
        self.assertEqual(
            self.configs.get(self.registry_id)["project"]["runtime"], "python3.12"
        )

    def test_a_change_waits_for_the_run_that_has_not_ended(self):
        self.configure(language="python", runtime="python3.12")
        self.started(mode="manual", overlay="aws/lambda")

        res = self.client.post(
            RUNTIME, json={"runtime": "python3.13", "mode": "manual"}, headers=self.h()
        )

        self.assertEqual(res.status_code, 409, res.text)


if __name__ == "__main__":
    unittest.main()
