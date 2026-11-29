from __future__ import annotations

import unittest
from pathlib import Path

from action_platform.core.vulnerabilities.lockfiles import (
    lockfile_of,
    node,
    parse,
    python,
)

FIXTURES = Path(__file__).parent / "fixtures"


def read(name: str) -> str:
    return (FIXTURES / f"{name}.fixture").read_text(encoding="utf-8")


def by_name(packages):
    return {p.name: p for p in packages}


class LockfileRegistryTest(unittest.TestCase):
    def test_known_names(self):
        for name in (
            "poetry.lock",
            "uv.lock",
            "requirements.txt",
            "requirements-dev.txt",
            "requirements.prod.txt",
            "package-lock.json",
            "pnpm-lock.yaml",
            "yarn.lock",
        ):
            self.assertIsNotNone(lockfile_of(name), name)

        for name in ("package.json", "pyproject.toml", "requirements.in", "README.md"):
            self.assertIsNone(lockfile_of(name), name)

    def test_unreadable_file_yields_nothing(self):
        self.assertEqual(parse("package-lock.json", "{not json"), [])
        self.assertEqual(parse("poetry.lock", "[[package"), [])
        self.assertEqual(parse("README.md", "anything"), [])


class PythonTest(unittest.TestCase):
    def test_poetry_with_pyproject(self):
        found = by_name(
            python.poetry_lock(
                "poetry.lock", read("poetry.lock"), read("pyproject.toml")
            )
        )

        self.assertEqual(found["starlette"].version, "0.38.2")
        self.assertFalse(found["starlette"].direct)
        self.assertEqual(
            found["starlette"].path, ("fastapi 0.115.0", "starlette 0.38.2")
        )
        self.assertEqual(
            found["anyio"].path, ("fastapi 0.115.0", "starlette 0.38.2", "anyio 4.4.0")
        )
        self.assertTrue(found["pyjwt"].direct)
        self.assertEqual(found["pyjwt"].ecosystem, "PyPI")

    def test_poetry_without_pyproject_does_not_guess(self):
        found = by_name(python.poetry_lock("poetry.lock", read("poetry.lock")))

        self.assertIsNone(found["starlette"].direct)
        self.assertIsNone(found["starlette"].path)

    def test_uv_root_dependencies_are_direct(self):
        found = by_name(python.uv_lock("uv.lock", read("uv.lock")))

        self.assertNotIn("app", found)
        self.assertTrue(found["httpx"].direct)
        self.assertTrue(found["pytest"].direct)
        self.assertEqual(found["certifi"].path, ("httpx 0.27.0", "certifi 2024.2.2"))

    def test_pip_compile_notes(self):
        found = by_name(
            python.requirements("requirements.txt", read("requirements.txt"))
        )

        self.assertEqual(set(found), {"anyio", "fastapi", "h11", "httpx", "starlette"})
        self.assertTrue(found["fastapi"].direct)
        self.assertFalse(found["starlette"].direct)
        self.assertEqual(
            found["starlette"].path, ("fastapi 0.100.0", "starlette 0.27.0")
        )
        self.assertEqual(found["h11"].path, ("httpx 0.25.0", "h11 0.14.0"))

    def test_plain_pins_only(self):
        found = by_name(
            python.requirements("requirements-dev.txt", read("requirements-dev.txt"))
        )

        self.assertEqual(set(found), {"django", "flask"})
        self.assertEqual(found["django"].version, "4.2.1")
        self.assertTrue(found["flask"].direct)


class NodeTest(unittest.TestCase):
    def test_package_lock_v3(self):
        found = {
            (p.name, p.version): p
            for p in node.package_lock("package-lock.json", read("package-lock.json"))
        }

        self.assertTrue(found[("axios", "1.6.8")].direct)
        self.assertEqual(
            found[("follow-redirects", "1.15.5")].path,
            ("axios 1.6.8", "follow-redirects 1.15.5"),
        )
        self.assertEqual(
            found[("postcss", "8.4.31")].path, ("vite 6.0.0", "postcss 8.4.31")
        )
        self.assertIsNone(found[("postcss", "8.5.0")].path)
        self.assertEqual(found[("axios", "1.6.8")].ecosystem, "npm")

    def test_package_lock_v1_with_package_json(self):
        found = by_name(
            node.package_lock(
                "package-lock.json",
                read("package-lock-v1.json"),
                read("package-v1.json"),
            )
        )

        self.assertTrue(found["express"].direct)
        self.assertEqual(found["qs"].path, ("express 4.17.1", "qs 6.7.0"))

    def test_pnpm_v9(self):
        found = by_name(node.pnpm_lock("pnpm-lock.yaml", read("pnpm-lock.yaml")))

        self.assertEqual(found["axios"].version, "1.6.8")
        self.assertTrue(found["axios"].direct)
        self.assertTrue(found["@vitejs/plugin-react"].direct)
        self.assertEqual(
            found["follow-redirects"].path, ("axios 1.6.8", "follow-redirects 1.15.5")
        )

    def test_pnpm_v6(self):
        found = by_name(node.pnpm_lock("pnpm-lock.yaml", read("pnpm-lock-v6.yaml")))

        self.assertTrue(found["axios"].direct)
        self.assertFalse(found["follow-redirects"].direct)
        self.assertEqual(found["follow-redirects"].version, "1.15.5")

    def test_yarn_v1(self):
        found = by_name(
            node.yarn_lock("yarn.lock", read("yarn.lock"), read("package-yarn.json"))
        )

        self.assertEqual(found["@babel/code-frame"].version, "7.12.13")
        self.assertTrue(found["lodash"].direct)
        self.assertEqual(
            found["@babel/highlight"].path,
            ("@babel/code-frame 7.12.13", "@babel/highlight 7.13.10"),
        )

    def test_yarn_without_package_json(self):
        found = by_name(node.yarn_lock("yarn.lock", read("yarn.lock")))

        self.assertIsNone(found["lodash"].direct)

    def test_yarn_berry_workspace(self):
        found = by_name(node.yarn_lock("yarn.lock", read("yarn-berry.lock")))

        self.assertEqual(set(found), {"lodash"})
        self.assertTrue(found["lodash"].direct)
        self.assertEqual(found["lodash"].version, "4.17.20")


if __name__ == "__main__":
    unittest.main()
