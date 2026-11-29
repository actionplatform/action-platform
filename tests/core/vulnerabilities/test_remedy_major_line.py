from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from action_platform.core.vulnerabilities.remedy import (
    Bump,
    Remedy,
    Vulnerable,
    bumps,
    pnpm_workspace,
    raise_node,
    scope_by_parent,
    still_vulnerable,
)

PACKAGE_JSON = json.dumps(
    {"name": "sdk", "devDependencies": {"glob": "^7.2.0", "rimraf": "^5.0.0"}},
    indent=2,
)


def lock(brace_1: str, brace_2: str) -> str:
    return json.dumps(
        {
            "lockfileVersion": 3,
            "packages": {
                "": {"devDependencies": {"glob": "^7.2.0", "rimraf": "^5.0.0"}},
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
                "node_modules/brace-expansion": {"version": brace_1, "dev": True},
                "node_modules/rimraf": {
                    "version": "5.0.5",
                    "dev": True,
                    "dependencies": {"minimatch": "^9.0.1"},
                },
                "node_modules/rimraf/node_modules/minimatch": {
                    "version": "9.0.3",
                    "dev": True,
                    "dependencies": {"brace-expansion": "^2.0.1"},
                },
                "node_modules/rimraf/node_modules/brace-expansion": {
                    "version": brace_2,
                    "dev": True,
                },
            },
        }
    )


ROWS = [
    Vulnerable(
        "package-lock.json",
        "npm",
        "brace-expansion",
        "1.1.11",
        "1.1.12",
        False,
        "CVE-2025-5889",
    ),
    Vulnerable(
        "package-lock.json",
        "npm",
        "brace-expansion",
        "2.0.1",
        "2.0.2",
        False,
        "CVE-2025-5889",
    ),
]


class PerLineBumpTest(unittest.TestCase):
    def test_one_bump_per_installed_major_line(self):
        found = bumps(ROWS)

        self.assertEqual(
            [(b.versions, b.target) for b in found],
            [(("1.1.11",), "1.1.12"), (("2.0.1",), "2.0.2")],
        )

    def test_one_line_keeps_one_bump(self):
        found = bumps(
            [
                Vulnerable("package-lock.json", "npm", "axios", "1.6.0", "1.6.8"),
                Vulnerable("package-lock.json", "npm", "axios", "1.5.0", "1.12.0"),
            ]
        )

        self.assertEqual(
            [(b.versions, b.target) for b in found], [(("1.5.0", "1.6.0"), "1.12.0")]
        )

    def test_still_vulnerable_judges_each_line_by_its_own_target(self):
        found = bumps(ROWS)

        self.assertEqual(
            still_vulnerable(
                "package-lock.json", lock("1.1.12", "2.0.2"), PACKAGE_JSON, found
            ),
            [],
        )
        self.assertEqual(
            [
                b.target
                for b in still_vulnerable(
                    "package-lock.json", lock("1.1.12", "2.0.1"), PACKAGE_JSON, found
                )
            ],
            ["2.0.2"],
        )


class ScopeByParentTest(unittest.TestCase):
    def test_each_copy_is_scoped_under_the_chain_that_pulls_it_in(self):
        found, left = scope_by_parent(
            "package-lock.json", lock("1.1.11", "2.0.1"), PACKAGE_JSON, bumps(ROWS)
        )

        self.assertEqual(left, [])
        self.assertEqual(
            [b.parents for b in found],
            [
                ((("glob", "7.2.3"), ("minimatch", "3.1.2")),),
                ((("rimraf", "5.0.5"), ("minimatch", "9.0.3")),),
            ],
        )

    def test_npm_nested_overrides_instead_of_one_global_pin(self):
        found, _ = scope_by_parent(
            "package-lock.json", lock("1.1.11", "2.0.1"), PACKAGE_JSON, bumps(ROWS)
        )
        text, left = raise_node(PACKAGE_JSON, "npm", found)

        self.assertEqual(left, [])
        self.assertEqual(
            json.loads(text)["overrides"],
            {
                "glob": {"minimatch": {"brace-expansion": "^1.1.12"}},
                "rimraf": {"minimatch": {"brace-expansion": "^2.0.2"}},
            },
        )

    def test_pnpm_and_yarn_keys(self):
        found, _ = scope_by_parent(
            "package-lock.json", lock("1.1.11", "2.0.1"), PACKAGE_JSON, bumps(ROWS)
        )

        self.assertEqual(
            json.loads(raise_node(PACKAGE_JSON, "pnpm", found)[0])["pnpm"]["overrides"],
            {
                "minimatch@3.1.2>brace-expansion": "^1.1.12",
                "minimatch@9.0.3>brace-expansion": "^2.0.2",
            },
        )
        self.assertEqual(
            json.loads(raise_node(PACKAGE_JSON, "yarn", found)[0])["resolutions"],
            {
                "glob/minimatch/brace-expansion": "^1.1.12",
                "rimraf/minimatch/brace-expansion": "^2.0.2",
            },
        )
        self.assertIn(
            "  'minimatch@3.1.2>brace-expansion': '^1.1.12'",
            pnpm_workspace(None, found),
        )

    def test_a_copy_without_a_distinct_chain_is_left(self):
        flat = json.loads(lock("1.1.11", "2.0.1"))
        flat["packages"]["node_modules/brace-expansion"]["version"] = "1.1.11"
        flat["packages"][""]["devDependencies"]["brace-expansion"] = "^1.1.7"
        manifest = json.dumps(
            {
                "devDependencies": {
                    "brace-expansion": "^1.1.7",
                    "glob": "^7.2.0",
                    "rimraf": "^5.0.0",
                }
            }
        )
        found, left = scope_by_parent(
            "package-lock.json", json.dumps(flat), manifest, bumps(ROWS)
        )

        self.assertEqual([x.bump.target for x in left], ["1.1.12"])
        self.assertIn("does not tell the parents", left[0].reason)
        self.assertEqual([b.target for b in found], ["2.0.2"])

    def test_one_line_is_left_as_it_was(self):
        single = [b for b in bumps(ROWS) if b.target == "2.0.2"]
        found, left = scope_by_parent(
            "package-lock.json", lock("1.1.11", "2.0.1"), PACKAGE_JSON, single
        )

        self.assertEqual((found, left), (single, []))


class RemedyPerLineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "package.json").write_text(PACKAGE_JSON, encoding="utf-8")
        (self.root / "package-lock.json").write_text(
            lock("1.1.11", "2.0.1"), encoding="utf-8"
        )
        self.calls: list[list[str]] = []

    def tearDown(self):
        self.tmp.cleanup()

    def run_npm(self, args, cwd):
        self.calls.append(args)
        (cwd / "package-lock.json").write_text(
            lock("1.1.12", "2.0.2"), encoding="utf-8"
        )

        return subprocess.CompletedProcess(args, 0, "", "")

    def test_brace_expansion_1_and_2_each_move_inside_their_line(self):
        result = Remedy(self.root, self.run_npm).apply(bumps(ROWS))

        self.assertEqual(sorted(b.target for b in result.fixed), ["1.1.12", "2.0.2"])
        self.assertEqual(result.left, [])
        self.assertEqual(len(self.calls), 1)
        overrides = json.loads(
            (self.root / "package.json").read_text(encoding="utf-8")
        )["overrides"]
        self.assertEqual(overrides["glob"]["minimatch"]["brace-expansion"], "^1.1.12")
        self.assertEqual(overrides["rimraf"]["minimatch"]["brace-expansion"], "^2.0.2")
        self.assertNotIn("brace-expansion", overrides)

    def test_a_line_npm_did_not_move_is_reported_alone(self):
        def partial(args, cwd):
            self.calls.append(args)
            (cwd / "package-lock.json").write_text(
                lock("1.1.12", "2.0.1"), encoding="utf-8"
            )

            return subprocess.CompletedProcess(args, 0, "", "")

        result = Remedy(self.root, partial).apply(bumps(ROWS))

        self.assertEqual([b.target for b in result.fixed], ["1.1.12"])
        self.assertEqual([x.bump.target for x in result.left], ["2.0.2"])
        self.assertIn("kept a version below 2.0.2", result.left[0].reason)


class BumpLineTest(unittest.TestCase):
    def test_line_of_a_bump(self):
        bump = Bump(
            "package-lock.json", "npm", "tinypool", ("0.8.4",), "2.0.0", False, ()
        )

        self.assertEqual(bump.line, (0, 8))


if __name__ == "__main__":
    unittest.main()
