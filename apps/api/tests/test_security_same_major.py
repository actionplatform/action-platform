"""A fix inside the installed major line comes first: each installed copy is offered the fix of its own line, and a cross-major jump is called out only where its line has none."""

from __future__ import annotations

import json

from tests.test_security_scan import SecurityCase

BASE = "/api/v1/projects/p1/security"
LOCK = {
    "lockfileVersion": 3,
    "packages": {
        "": {"devDependencies": {"glob": "^7", "rimraf": "^5", "vitest": "^1"}},
        "node_modules/glob": {
            "version": "7.2.3",
            "dev": True,
            "dependencies": {"minimatch": "^3"},
        },
        "node_modules/minimatch": {
            "version": "3.1.2",
            "dev": True,
            "dependencies": {"brace-expansion": "^1.1.7"},
        },
        "node_modules/brace-expansion": {"version": "1.1.11", "dev": True},
        "node_modules/rimraf": {
            "version": "5.0.5",
            "dev": True,
            "dependencies": {"minimatch": "^9"},
        },
        "node_modules/rimraf/node_modules/minimatch": {
            "version": "9.0.3",
            "dev": True,
            "dependencies": {"brace-expansion": "^2.0.1"},
        },
        "node_modules/rimraf/node_modules/brace-expansion": {
            "version": "2.0.1",
            "dev": True,
        },
        "node_modules/vitest": {
            "version": "1.6.0",
            "dev": True,
            "dependencies": {"tinypool": "^0.8"},
        },
        "node_modules/tinypool": {"version": "0.8.4", "dev": True},
    },
}
BRACE = {
    "id": "GHSA-v6h2-p8h4-qcjw",
    "aliases": ["CVE-2025-5889"],
    "summary": "brace-expansion Regular Expression Denial of Service",
    "modified": "2026-11-01T00:00:00Z",
    "database_specific": {"severity": "LOW"},
    "affected": [
        {
            "package": {"ecosystem": "npm", "name": "brace-expansion"},
            "ranges": [
                {
                    "type": "SEMVER",
                    "events": [{"introduced": "1.0.0"}, {"fixed": "1.1.12"}],
                }
            ],
        },
        {
            "package": {"ecosystem": "npm", "name": "brace-expansion"},
            "ranges": [
                {
                    "type": "SEMVER",
                    "events": [{"introduced": "2.0.0"}, {"fixed": "2.0.2"}],
                }
            ],
        },
    ],
}
TINYPOOL = {
    "id": "GHSA-tiny-pool-0001",
    "summary": "tinypool flaw",
    "modified": "2026-11-01T00:00:00Z",
    "database_specific": {"severity": "LOW"},
    "affected": [
        {
            "package": {"ecosystem": "npm", "name": "tinypool"},
            "ranges": [
                {"type": "SEMVER", "events": [{"introduced": "0"}, {"fixed": "2.0.0"}]}
            ],
        }
    ],
}


class SameMajorTest(SecurityCase):
    def setUp(self):
        super().setUp()
        self.host.refs["main"] = {"package-lock.json": json.dumps(LOCK)}

        for record, name in ((BRACE, "brace-expansion"), (TINYPOOL, "tinypool")):
            self.osv.records[record["id"]] = record
            self.osv.affects[name] = [record["id"]]

        self.scan()

    def section(self, package: str) -> str:
        text = self.client.get(f"{BASE}/prompt", headers=self.h()).text

        return text.split(f": {package} (npm)", 1)[1].split("\n### ", 1)[0]

    def test_each_copy_is_offered_the_fix_of_its_own_major_line(self):
        section = self.section("brace-expansion")

        self.assertIn(
            "- Fixed in, per installed version: 1.1.11 → 1.1.12 (same major line); 2.0.1 → 2.0.2 (same major line)",
            section,
        )
        self.assertIn(
            "- Action: bump each installed copy of `brace-expansion` inside its own major line: 1.1.11 → 1.1.12, 2.0.1 → 2.0.2.",
            section,
        )
        self.assertNotIn("major bump", section)

    def test_a_cross_major_jump_is_called_out_only_without_a_same_major_fix(self):
        section = self.section("tinypool")

        self.assertIn(
            "0.8.4 → 2.0.0 (new major: OSV lists no fix inside 0.8.x)", section
        )
        self.assertIn(
            "No fix exists inside the major line of 0.8.4: that move is a major bump",
            section,
        )

    def test_the_api_keeps_the_highest_fix_for_the_tab(self):
        items = self.client.get(BASE, headers=self.h()).json()["items"]
        brace = next(i for i in items if i["package"] == "brace-expansion")

        self.assertEqual(brace["fixed_in"], "2.0.2")
        self.assertEqual(brace["versions"], ["1.1.11", "2.0.1"])
