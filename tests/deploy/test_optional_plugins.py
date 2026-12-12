import unittest
from pathlib import Path

import tomllib

API = Path(__file__).resolve().parents[2] / "apps" / "api"
PLUGINS = {
    "apx-aws-amplify",
    "apx-aws-lambda",
    "apx-dokploy",
    "apx-jenkins",
    "apx-sentry",
}


def load(name):
    return tomllib.loads((API / name).read_text(encoding="utf-8"))


def names(requirements):
    return {
        r.split(";")[0]
        .split("[")[0]
        .split(">")[0]
        .split("=")[0]
        .split("<")[0]
        .strip()
        .lower()
        for r in requirements
    }


class OptionalPluginsTest(unittest.TestCase):
    def test_no_apx_package_is_a_hard_dependency(self):
        project = load("pyproject.toml")["project"]

        self.assertEqual(
            {n for n in names(project["dependencies"]) if n.startswith("apx-")}, set()
        )
        self.assertEqual(names(project["optional-dependencies"]["plugins"]), PLUGINS)

    def test_the_lock_marks_every_apx_package_optional(self):
        packages = [
            p for p in load("poetry.lock")["package"] if p["name"].startswith("apx-")
        ]

        self.assertEqual({p["name"] for p in packages}, PLUGINS)
        self.assertEqual([p["name"] for p in packages if not p["optional"]], [])
