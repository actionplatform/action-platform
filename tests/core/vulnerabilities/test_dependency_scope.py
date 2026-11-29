from __future__ import annotations

import json
import unittest
from pathlib import Path

from action_platform.core.vulnerabilities.lockfiles import parse
from action_platform.core.vulnerabilities.packages import Package
from action_platform.core.vulnerabilities.scanner import _merge

FIXTURES = Path(__file__).parent / "fixtures"

SDK_PACKAGE_JSON = json.dumps(
    {
        "name": "sdk",
        "dependencies": {"undici": "^6.0.0"},
        "devDependencies": {"vitest": "^1.6.0", "glob": "^7.2.0"},
    }
)
SDK_LOCK = json.dumps(
    {
        "lockfileVersion": 3,
        "packages": {
            "": {
                "dependencies": {"undici": "^6.0.0"},
                "devDependencies": {"vitest": "^1.6.0", "glob": "^7.2.0"},
            },
            "node_modules/undici": {"version": "6.19.0"},
            "node_modules/vitest": {
                "version": "1.6.0",
                "dev": True,
                "dependencies": {"tinypool": "^0.8.0", "vite": "^5.0.0"},
            },
            "node_modules/tinypool": {"version": "0.8.4", "dev": True},
            "node_modules/vite": {"version": "5.2.0", "dev": True},
            "node_modules/glob": {
                "version": "7.2.3",
                "dev": True,
                "dependencies": {"minimatch": "^3.1.1"},
            },
            "node_modules/minimatch": {
                "version": "3.1.2",
                "dev": True,
                "dependencies": {"brace-expansion": "^1.1.7"},
            },
            "node_modules/brace-expansion": {"version": "1.1.11", "dev": True},
        },
    }
)


def scope(packages: list[Package]) -> dict[str, bool | None]:
    return {p.name: p.dev for p in packages}


class NodeScopeTest(unittest.TestCase):
    def test_package_lock_dev_flag(self):
        found = scope(parse("package-lock.json", SDK_LOCK, SDK_PACKAGE_JSON))

        self.assertEqual(
            found,
            {
                "undici": False,
                "vitest": True,
                "tinypool": True,
                "vite": True,
                "glob": True,
                "minimatch": True,
                "brace-expansion": True,
            },
        )

    def test_package_lock_v1_dev_flag(self):
        lock = json.dumps(
            {
                "lockfileVersion": 1,
                "dependencies": {
                    "axios": {"version": "1.6.8"},
                    "jest": {"version": "29.0.0", "dev": True},
                },
            }
        )

        self.assertEqual(
            scope(parse("package-lock.json", lock, None)),
            {"axios": False, "jest": True},
        )

    def test_pnpm_reach_from_dev_importers(self):
        text = (FIXTURES / "pnpm-lock.yaml.fixture").read_text(encoding="utf-8")

        self.assertEqual(
            scope(parse("pnpm-lock.yaml", text)),
            {
                "@vitejs/plugin-react": True,
                "axios": False,
                "follow-redirects": False,
            },
        )

    def test_yarn_classic_reach_from_package_json(self):
        lock = "\n".join(
            [
                "axios@^1.6.0:",
                '  version "1.6.8"',
                "  dependencies:",
                '    follow-redirects "^1.15.0"',
                "",
                "follow-redirects@^1.15.0:",
                '  version "1.15.5"',
                "",
                "vitest@^1.6.0:",
                '  version "1.6.0"',
                "  dependencies:",
                '    follow-redirects "^1.15.0"',
                '    tinypool "^0.8.0"',
                "",
                "tinypool@^0.8.0:",
                '  version "0.8.4"',
                "",
            ]
        )
        manifest = json.dumps(
            {
                "dependencies": {"axios": "^1.6.0"},
                "devDependencies": {"vitest": "^1.6.0"},
            }
        )

        self.assertEqual(
            scope(parse("yarn.lock", lock, manifest)),
            {
                "axios": False,
                "follow-redirects": False,
                "vitest": True,
                "tinypool": True,
            },
        )

    def test_yarn_without_package_json_does_not_guess(self):
        lock = 'axios@^1.6.0:\n  version "1.6.8"\n'

        self.assertEqual(scope(parse("yarn.lock", lock)), {"axios": None})


POETRY_2 = """
[[package]]
name = "httpx"
version = "0.27.0"
groups = ["main"]

[[package]]
name = "pytest"
version = "8.0.0"
groups = ["dev"]

[[package]]
name = "pygments"
version = "2.17.0"
groups = ["dev", "docs"]
"""
POETRY_1 = """
[[package]]
name = "httpx"
version = "0.27.0"
category = "main"

[[package]]
name = "pytest"
version = "8.0.0"
category = "dev"
"""
POETRY_NO_GROUPS = """
[[package]]
name = "httpx"
version = "0.27.0"

[package.dependencies]
certifi = "*"

[[package]]
name = "certifi"
version = "2024.2.2"

[[package]]
name = "pytest"
version = "8.0.0"

[package.dependencies]
pluggy = "*"

[[package]]
name = "pluggy"
version = "1.4.0"
"""
PYPROJECT = """
[tool.poetry.dependencies]
python = "^3.10"
httpx = "^0.27"

[tool.poetry.group.dev.dependencies]
pytest = "^8"
"""


class PythonScopeTest(unittest.TestCase):
    def test_poetry_2_groups(self):
        self.assertEqual(
            scope(parse("poetry.lock", POETRY_2, PYPROJECT)),
            {"httpx": False, "pytest": True, "pygments": True},
        )

    def test_poetry_1_category(self):
        self.assertEqual(
            scope(parse("poetry.lock", POETRY_1)),
            {"httpx": False, "pytest": True},
        )

    def test_poetry_without_groups_reads_pyproject(self):
        self.assertEqual(
            scope(parse("poetry.lock", POETRY_NO_GROUPS, PYPROJECT)),
            {"httpx": False, "certifi": False, "pytest": True, "pluggy": True},
        )

    def test_poetry_without_groups_or_pyproject_does_not_guess(self):
        self.assertEqual(
            set(scope(parse("poetry.lock", POETRY_NO_GROUPS)).values()), {None}
        )

    def test_uv_dev_dependencies(self):
        lock = """
version = 1

[[package]]
name = "app"
version = "0.1.0"
source = { editable = "." }
dependencies = [{ name = "httpx" }]

[package.dev-dependencies]
dev = [{ name = "pytest" }]

[[package]]
name = "httpx"
version = "0.27.0"
source = { registry = "https://pypi.org/simple" }

[[package]]
name = "pytest"
version = "8.0.0"
source = { registry = "https://pypi.org/simple" }
"""

        self.assertEqual(
            scope(parse("uv.lock", lock)), {"httpx": False, "pytest": True}
        )

    def test_uv_extras_are_runtime(self):
        text = (FIXTURES / "uv.lock.fixture").read_text(encoding="utf-8")

        self.assertFalse(scope(parse("uv.lock", text))["pytest"])

    def test_requirements_named_for_dev_or_test(self):
        pins = "pytest==8.0.0\n"

        for name, dev in (
            ("requirements-dev.txt", True),
            ("requirements_test.txt", True),
            ("requirements.tests.txt", True),
            ("requirements.txt", None),
            ("requirements-devops.txt", None),
        ):
            self.assertEqual(scope(parse(name, pins))["pytest"], dev, name)


class OtherScopeTest(unittest.TestCase):
    def test_composer_packages_dev(self):
        text = (FIXTURES / "composer.lock.fixture").read_text(encoding="utf-8")
        found = scope(parse("composer.lock", text))

        self.assertTrue(found["phpunit/phpunit"])
        self.assertEqual(
            {v for k, v in found.items() if k != "phpunit/phpunit"}, {False}
        )

    def test_maven_test_scope(self):
        pom = """<project>
  <dependencies>
    <dependency><groupId>a</groupId><artifactId>lib</artifactId><version>1.0</version></dependency>
    <dependency><groupId>junit</groupId><artifactId>junit</artifactId><version>4.12</version><scope>test</scope></dependency>
  </dependencies>
</project>"""

        self.assertEqual(
            scope(parse("pom.xml", pom)), {"a:lib": False, "junit:junit": True}
        )

    def test_a_lockfile_that_does_not_say_leaves_it_unknown(self):
        text = (FIXTURES / "Cargo.lock.fixture").read_text(encoding="utf-8")

        self.assertEqual(set(scope(parse("Cargo.lock", text)).values()), {None})


class MergeScopeTest(unittest.TestCase):
    def pkg(self, dev: bool | None, manifest: str) -> Package:
        return Package("npm", "minimatch", "3.1.2", manifest, dev=dev)

    def test_runtime_anywhere_wins(self):
        merged = _merge([self.pkg(True, "a"), self.pkg(False, "b")])

        self.assertIs(merged[0].dev, False)

    def test_dev_only_when_every_copy_says_dev(self):
        self.assertIs(_merge([self.pkg(True, "a"), self.pkg(True, "b")])[0].dev, True)
        self.assertIsNone(_merge([self.pkg(True, "a"), self.pkg(None, "b")])[0].dev)


if __name__ == "__main__":
    unittest.main()
