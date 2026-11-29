"""Runtime or dev: a vulnerable package that only devDependencies pull in never counts as running in production, sorts after the runtime ones and says so in the fix prompt."""

from __future__ import annotations

import json
from datetime import datetime

from tests.test_security_scan import SecurityCase

BASE = "/api/v1/projects/p1/security"
LOCK = {
    "lockfileVersion": 3,
    "packages": {
        "": {
            "dependencies": {"axios": "^1"},
            "devDependencies": {"vitest": "^1"},
        },
        "node_modules/axios": {"version": "1.6.8"},
        "node_modules/vitest": {
            "version": "1.6.0",
            "dev": True,
            "dependencies": {"tinypool": "^0.8"},
        },
        "node_modules/tinypool": {"version": "0.8.4", "dev": True},
    },
}
TINYPOOL = {
    "id": "GHSA-tiny-pool-0001",
    "aliases": ["CVE-2026-40001"],
    "summary": "Prototype pollution in worker options",
    "modified": "2026-11-01T00:00:00Z",
    "database_specific": {"severity": "CRITICAL"},
    "affected": [
        {
            "package": {"ecosystem": "npm", "name": "tinypool"},
            "ranges": [
                {"type": "SEMVER", "events": [{"introduced": "0"}, {"fixed": "2.0.0"}]}
            ],
        }
    ],
}


class DependencyScopeTest(SecurityCase):
    def setUp(self):
        super().setUp()
        self.host.refs["main"] = {"package-lock.json": json.dumps(LOCK)}
        self.host.refs["v1.0.0"] = {"package-lock.json": json.dumps(LOCK)}
        self.deploy("prod", "v1.0.0", datetime(2026, 11, 1))
        self.osv.records[TINYPOOL["id"]] = TINYPOOL
        self.osv.affects["tinypool"] = [TINYPOOL["id"]]
        self.scan()

    def items(self, filter: str = "all") -> list[dict]:
        return self.client.get(f"{BASE}?filter={filter}", headers=self.h()).json()[
            "items"
        ]

    def test_each_finding_says_runtime_or_dev(self):
        scopes = {i["package"]: i["scope"] for i in self.items()}

        self.assertEqual(scopes, {"axios": "runtime", "tinypool": "dev"})

    def test_a_dev_dependency_in_production_does_not_run_there(self):
        items = {i["package"]: i for i in self.items()}

        self.assertTrue(items["axios"]["in_production"])
        self.assertFalse(items["tinypool"]["in_production"])
        self.assertEqual([i["package"] for i in self.items("prod")], ["axios"])
        summary = self.client.get(BASE, headers=self.h()).json()["summary"]
        self.assertEqual(summary["in_production"], 1)

    def test_dev_findings_sort_after_runtime_ones_whatever_the_severity(self):
        self.assertEqual([i["package"] for i in self.items()], ["axios", "tinypool"])

    def test_the_fix_prompt_never_says_a_dev_dependency_runs_in_production(self):
        text = self.client.get(f"{BASE}/prompt", headers=self.h()).text
        tinypool = text.split("tinypool (npm), critical", 1)[1].split("\n### ", 1)[0]
        axios = text.split("axios (npm), high", 1)[1].split("\n### ", 1)[0]

        self.assertIn(
            "- Scope: dev dependency only; it does not run in production", tinypool
        )
        self.assertNotIn("Runs in production", tinypool)
        self.assertIn("- Scope: runtime dependency", axios)
        self.assertIn("- Runs in production: yes", axios)
        self.assertLess(text.index("axios (npm)"), text.index("tinypool (npm)"))

    def test_the_finding_row_keeps_it(self):
        from app.core.db.models import VulnerabilityFinding

        with self.app.state.db.session() as s:
            rows = {
                (r.package, r.ref_kind): r.dev for r in s.query(VulnerabilityFinding)
            }

        self.assertEqual(rows[("tinypool", "scope")], True)
        self.assertEqual(rows[("axios", "branch")], False)
