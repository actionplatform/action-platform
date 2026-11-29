"""The toolchain CI installs, read with the lockfiles: the fix prompt names the package manager version to regenerate lockfiles with."""

from __future__ import annotations

import json

from tests.test_security_scan import LOCK, SecurityCase

BASE = "/api/v1/projects/p1/security"
CI = """jobs:
  test:
    strategy:
      matrix:
        node: [18, 20]
    steps:
      - uses: actions/setup-node@v4
        with:
          node-version: ${{ matrix.node }}
      - run: npm ci
"""


class ToolchainTest(SecurityCase):
    def setUp(self):
        super().setUp()
        self.host.refs["main"] = {
            "package-lock.json": json.dumps(LOCK),
            "package.json": json.dumps(
                {"dependencies": {"axios": "^1"}, "engines": {"node": ">=18"}}
            ),
            ".github/workflows/ci.yml": CI,
        }

    def prompt(self) -> str:
        return self.client.get(f"{BASE}/prompt", headers=self.h()).text

    def test_the_scan_keeps_what_ci_installs(self):
        from app.core.db.models import SecurityScan

        self.scan()

        with self.app.state.db.session() as s:
            chains = json.loads(s.get(SecurityScan, "a1").toolchain)

        self.assertEqual(
            chains,
            [
                {
                    "root": "",
                    "tools": [
                        {
                            "name": "node",
                            "versions": ["18", "20"],
                            "source": ".github/workflows/ci.yml",
                        }
                    ],
                    "engines": {"node": ">=18"},
                }
            ],
        )

    def test_the_prompt_names_the_npm_ci_runs_and_how_to_relock_with_it(self):
        self.scan()
        text = self.prompt()

        self.assertIn(
            "- Toolchain: Node 18, 20 (from `.github/workflows/ci.yml`); npm 10 (the npm Node 18 ships); engines node `>=18`.",
            text,
        )
        self.assertIn(
            "- Regenerate `npm` lockfiles with npm 10, the version CI runs, never a newer one: `npx --yes npm@10 install --package-lock-only`.",
            text,
        )
        self.assertIn("Key an override by its parent", text)
        self.assertIn("see Toolchain under Apps", text)

    def test_a_package_manager_field_wins_over_the_bundled_npm(self):
        self.host.refs["main"]["package.json"] = json.dumps(
            {"dependencies": {"axios": "^1"}, "packageManager": "npm@10.8.2"}
        )
        del self.host.refs["main"][".github/workflows/ci.yml"]
        self.scan()

        self.assertIn("npm 10.8.2 (from `package.json packageManager`)", self.prompt())

    def test_nothing_known_promises_nothing(self):
        self.host.refs["main"] = {"package-lock.json": json.dumps(LOCK)}
        self.scan()
        text = self.prompt()

        self.assertNotIn("Toolchain", text)
        self.assertIn("Key an override by its parent", text)
