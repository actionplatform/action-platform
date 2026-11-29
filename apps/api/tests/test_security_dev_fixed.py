"""A dev-only vulnerability of a library ships in no release: it is fixed as soon as the default branch no longer has it, with no release or deploy, while a runtime one still waits for the deploy."""

from __future__ import annotations

import json
from datetime import datetime

from tests.test_security_scan import SecurityCase
from tests.test_security_scope import LOCK, TINYPOOL

BASE = "/api/v1/projects/p1/security"
CLEAN = {
    "lockfileVersion": 3,
    "packages": {
        "": {"dependencies": {"left-pad": "^1"}},
        "node_modules/left-pad": {"version": "1.3.0"},
    },
}


class DevFixedOnMergeTest(SecurityCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import Scope

        self.scopes("prod")

        with self.app.state.db.session() as s:
            s.get(Scope, "scope-prod").kind = "library"

        self.host.refs["main"] = {"package-lock.json": json.dumps(LOCK)}
        self.host.refs["v1.0.0"] = {"package-lock.json": json.dumps(LOCK)}
        self.deploy("prod", "v1.0.0", datetime(2026, 11, 1))
        self.osv.records[TINYPOOL["id"]] = TINYPOOL
        self.osv.affects["tinypool"] = [TINYPOOL["id"]]
        self.scan()

    def item(self, package: str, filter: str = "all") -> dict | None:
        items = self.client.get(f"{BASE}?filter={filter}", headers=self.h()).json()[
            "items"
        ]

        return next((i for i in items if i["package"] == package), None)

    def merge(self) -> None:
        self.host.refs["main"] = {"package-lock.json": json.dumps(CLEAN)}
        self.scan()

    def test_open_while_the_default_branch_has_it(self):
        self.assertEqual(self.item("tinypool")["status"], "open")

    def test_fixed_once_merged_without_a_release_or_deploy(self):
        self.merge()

        self.assertIsNone(self.item("tinypool"))
        fixed = self.item("tinypool", "fixed")
        self.assertEqual(fixed["status"], "fixed")
        self.assertEqual(fixed["scope"], "dev")

    def test_a_runtime_one_still_waits_for_the_deploy(self):
        self.merge()

        self.assertEqual(self.item("axios")["status"], "fix_merged")
        self.assertEqual(self.item("axios")["apps"][0]["deploy_to"], ["prod"])

    def test_the_next_scan_keeps_it_fixed(self):
        self.merge()
        self.scan()

        self.assertIsNone(self.item("tinypool"))

    def test_the_prompt_says_a_dev_one_needs_no_deploy(self):
        text = self.client.get(f"{BASE}/prompt", headers=self.h()).text
        verification = text.split("## Verification", 1)[1]

        self.assertIn(
            "A dev-only vulnerability (Scope: dev) ships in no release, so it needs no release or deploy",
            verification,
        )
