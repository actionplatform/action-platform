"""The engines a fixed version needs, from the npm registry: kept on the finding, compared in the fix prompt with the app's engines and the Node versions CI runs."""

from __future__ import annotations

import json

from tests.test_security_scan import SecurityCase

BASE = "/api/v1/projects/p1/security"
LOCK = {
    "lockfileVersion": 3,
    "packages": {
        "": {
            "dependencies": {"axios": "^1"},
            "devDependencies": {"vitest": "^1", "vite": "^5", "glob": "^7"},
        },
        "node_modules/axios": {"version": "1.6.8"},
        "node_modules/vitest": {
            "version": "1.6.0",
            "dev": True,
            "dependencies": {"tinypool": "^0.8"},
        },
        "node_modules/tinypool": {"version": "0.8.4", "dev": True},
        "node_modules/vite": {"version": "5.2.0", "dev": True},
        "node_modules/glob": {
            "version": "7.2.3",
            "dev": True,
            "dependencies": {"minimatch": "^3"},
        },
        "node_modules/minimatch": {"version": "3.1.2", "dev": True},
    },
}
CI = """jobs:
  test:
    strategy:
      matrix:
        node: [18, 20, 22]
    steps:
      - uses: actions/setup-node@v4
        with:
          node-version: ${{ matrix.node }}
"""
NODE_20 = {
    ("tinypool", "2.0.0"): {"node": "^20.0.0 || >=22.0.0"},
    ("minimatch", "11.0.0"): {"node": "20 || >=22"},
    ("vite", "7.0.0"): {"node": "^20.19.0 || >=22.12.0"},
    ("axios", "1.21.0"): {"node": ">=14"},
}


def record(name: str, fixed: str) -> dict:
    return {
        "id": f"GHSA-{name}",
        "summary": f"{name} flaw",
        "modified": "2026-11-01T00:00:00Z",
        "database_specific": {"severity": "HIGH"},
        "affected": [
            {
                "package": {"ecosystem": "npm", "name": name},
                "ranges": [
                    {
                        "type": "SEMVER",
                        "events": [{"introduced": "0"}, {"fixed": fixed}],
                    }
                ],
            }
        ],
    }


class EnginesTest(SecurityCase):
    def setUp(self):
        super().setUp()
        self.host.refs["main"] = {
            "package-lock.json": json.dumps(LOCK),
            "package.json": json.dumps({"engines": {"node": ">=18"}}),
            ".github/workflows/ci.yml": CI,
        }

        for name, fixed in (
            ("tinypool", "2.0.0"),
            ("minimatch", "11.0.0"),
            ("vite", "7.0.0"),
        ):
            self.osv.records[f"GHSA-{name}"] = record(name, fixed)
            self.osv.affects[name] = [f"GHSA-{name}"]

        self.npm_registry.docs = dict(NODE_20)

    def prompt(self) -> str:
        return self.client.get(f"{BASE}/prompt", headers=self.h()).text

    def section(self, text: str, package: str) -> str:
        return text.split(f": {package} (npm)", 1)[1].split("\n### ", 1)[0]

    def test_a_fix_that_needs_node_20_is_flagged_for_an_app_on_18(self):
        self.scan()
        text = self.prompt()

        for package, fix in (
            ("tinypool", "2.0.0"),
            ("minimatch", "11.0.0"),
            ("vite", "7.0.0"),
        ):
            needs = NODE_20[(package, fix)]["node"]
            self.assertIn(
                f"- Engines: {package} {fix} needs node `{needs}`, but the app runs on 18.0.0 (engines `>=18`), 18 (`.github/workflows/ci.yml`). Moving to {fix} drops them: a breaking change for the app.",
                self.section(text, package),
            )

    def test_a_fix_that_fits_says_so(self):
        self.scan()

        self.assertIn(
            "- Engines: axios 1.21.0 needs node `>=14`, which every Node version the app declares or CI runs meets.",
            self.section(self.prompt(), "axios"),
        )

    def test_the_registry_is_asked_once_per_fixed_version(self):
        self.scan()
        self.scan()

        self.assertEqual(
            sorted(self.npm_registry.asked),
            sorted(NODE_20),
        )

    def test_a_registry_that_cannot_say_leaves_the_line_out(self):
        self.npm_registry.docs = {}
        self.npm_registry.engines = lambda name, version: None
        self.scan()

        self.assertNotIn("- Engines:", self.prompt())
