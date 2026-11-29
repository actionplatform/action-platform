"""A vulnerability's road to fixed: open while the default branch has it, fix merged once the branch is clean, released once the newest release is clean, fixed only when every scope that ran it runs a clean release; a successful deploy queues the scan that sees it."""

from __future__ import annotations

import json
from datetime import datetime

from app.services.jobs.kinds import Kind
from tests.test_security_scan import LOCK, SecurityCase

BASE = "/api/v1/projects/p1/security"
CLEAN = {
    "lockfileVersion": 3,
    "packages": {
        "": {"dependencies": {"left-pad": "^1"}},
        "node_modules/left-pad": {"version": "1.3.0"},
    },
}
AXIOS = "CVE-2026-31201"


class StatusTest(SecurityCase):
    def setUp(self):
        super().setUp()
        self.deploy("prod", "v1.0.0", datetime(2026, 11, 1))
        self.host.refs["v1.0.0"] = {"package-lock.json": json.dumps(LOCK)}
        self.host.refs["v1.1.0"] = {"package-lock.json": json.dumps(CLEAN)}

    def release(self, tag: str, at: datetime) -> None:
        from app.core.db.models import Release

        with self.app.state.db.session() as s:
            s.add(
                Release(
                    id=f"r-{tag}",
                    app_id="a1",
                    tag=tag,
                    version=tag.lstrip("v"),
                    source="platform",
                    published_at=at,
                )
            )

    def ship(self, tag: str, at: datetime, status: str = "success") -> None:
        from app.core.db.models import Deployment

        with self.app.state.db.session() as s:
            s.add(
                Deployment(
                    id=f"d-prod-{tag}",
                    app_id="a1",
                    target="t",
                    kind="dokploy",
                    stage="prod",
                    version=tag.lstrip("v"),
                    release_id=f"r-{tag}",
                    status=status,
                    executor="platform",
                    external_ref=f"prod-{tag}",
                    started_at=at,
                    finished_at=at,
                )
            )

    def axios(self, filter: str = "all") -> dict | None:
        items = self.client.get(f"{BASE}?filter={filter}", headers=self.h()).json()[
            "items"
        ]

        return next((i for i in items if i["id"] == AXIOS), None)

    def merge_fix(self) -> None:
        self.host.refs["main"] = {"package-lock.json": json.dumps(CLEAN)}

    def test_open_while_the_default_branch_has_it(self):
        self.scan()
        item = self.axios()

        self.assertEqual(item["status"], "open")
        self.assertEqual(item["apps"][0]["status"], "open")
        self.assertEqual(item["apps"][0]["deploy_to"], [])

    def test_fix_merged_then_released_then_fixed_once_deployed(self):
        self.scan()
        self.merge_fix()
        self.scan()
        merged = self.axios()

        self.assertEqual(merged["status"], "fix_merged")
        self.assertEqual(
            (
                merged["apps"][0]["status"],
                merged["apps"][0]["release"],
                merged["apps"][0]["deploy_to"],
            ),
            ("fix_merged", None, ["prod"]),
        )
        self.assertEqual([r["kind"] for r in merged["apps"][0]["refs"]], ["scope"])

        self.release("v1.1.0", datetime(2026, 11, 20))
        self.scan()
        released = self.axios()

        self.assertEqual(released["status"], "released")
        self.assertEqual(
            (released["apps"][0]["release"], released["apps"][0]["deploy_to"]),
            ("v1.1.0", ["prod"]),
        )
        self.assertIsNone(self.axios("fixed"))

        self.ship("v1.1.0", datetime(2026, 11, 21))
        self.scan()

        self.assertIsNone(self.axios())
        fixed = self.axios("fixed")
        self.assertEqual(fixed["status"], "fixed")
        self.assertIsNotNone(fixed["fixed_at"])
        body = self.client.get(BASE, headers=self.h()).json()
        self.assertEqual(body["filters"]["fixed"], 2)
        self.assertEqual(body["summary"]["total"], 0)

    def test_a_clean_branch_alone_does_not_fix_what_a_scope_runs(self):
        self.scan()
        self.merge_fix()
        self.scan()

        self.assertIsNotNone(self.axios())
        self.assertIsNone(self.axios("fixed"))

    def test_a_release_that_still_has_it_keeps_it_fix_merged(self):
        self.host.refs["v1.1.0"] = {"package-lock.json": json.dumps(LOCK)}
        self.release("v1.1.0", datetime(2026, 11, 20))
        self.merge_fix()
        self.scan()

        self.assertEqual(self.axios()["status"], "fix_merged")

    def test_a_successful_deploy_queues_a_scan_after_any_running_one(self):
        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            s.query(Job).delete()

        self.release("v1.1.0", datetime(2026, 11, 20))
        self.ship("v1.1.0", datetime(2026, 11, 21))

        with self.app.state.db.session() as s:
            jobs = s.query(Job).filter(Job.kind == Kind.SECURITY_SCAN).all()

        self.assertEqual([(j.app_id, j.status) for j in jobs], [("a1", "queued")])

    def test_a_verified_deploy_fixes_it(self):
        self.scan()
        self.merge_fix()
        self.release("v1.1.0", datetime(2026, 11, 20))
        self.ship("v1.1.0", datetime(2026, 11, 21), "verified")
        self.scan()

        self.assertIsNone(self.axios())
        self.assertEqual(self.axios("fixed")["status"], "fixed")

    def test_the_latest_verified_deploy_wins_over_an_older_success(self):
        from app.services.security.scan import deployed

        self.release("v1.1.0", datetime(2026, 11, 20))
        self.ship("v1.1.0", datetime(2026, 11, 21), "verified")

        with self.app.state.db.session() as s:
            self.assertEqual(deployed(s, "a1")["prod"][0], "1.1.0")

    def test_an_unverified_deploy_counts_as_running(self):
        from app.services.security.scan import deployed

        self.release("v1.1.0", datetime(2026, 11, 20))
        self.ship("v1.1.0", datetime(2026, 11, 21), "unverified")

        with self.app.state.db.session() as s:
            self.assertEqual(deployed(s, "a1")["prod"][0], "1.1.0")

    def test_a_failed_deploy_is_not_running(self):
        from app.services.security.scan import deployed

        self.release("v1.1.0", datetime(2026, 11, 20))
        self.ship("v1.1.0", datetime(2026, 11, 21), "failure")

        with self.app.state.db.session() as s:
            self.assertEqual(deployed(s, "a1")["prod"][0], "1.0.0")

    def test_a_status_change_to_verified_queues_a_scan(self):
        from app.core.db.models import Deployment, Job

        self.release("v1.1.0", datetime(2026, 11, 20))
        self.ship("v1.1.0", datetime(2026, 11, 21), "running")

        with self.app.state.db.session() as s:
            s.query(Job).delete()

        with self.app.state.db.session() as s:
            s.get(Deployment, "d-prod-v1.1.0").status = "verified"

        with self.app.state.db.session() as s:
            jobs = s.query(Job).filter(Job.kind == Kind.SECURITY_SCAN).all()

        self.assertEqual([(j.app_id, j.status) for j in jobs], [("a1", "queued")])

    def test_a_failed_deploy_queues_nothing(self):
        from app.core.db.models import Deployment, Job

        with self.app.state.db.session() as s:
            s.query(Job).delete()
            s.add(
                Deployment(
                    id="d-bad",
                    app_id="a1",
                    target="t",
                    kind="dokploy",
                    stage="prod",
                    version="1.1.0",
                    status="failure",
                    executor="platform",
                    external_ref="bad",
                    started_at=datetime(2026, 11, 21),
                    finished_at=datetime(2026, 11, 21),
                )
            )

        with self.app.state.db.session() as s:
            self.assertEqual(
                s.query(Job).filter(Job.kind == Kind.SECURITY_SCAN).count(), 0
            )

    def test_the_fix_prompt_says_release_and_deploy_instead_of_bump(self):
        self.scan()
        self.merge_fix()
        self.release("v1.1.0", datetime(2026, 11, 20))
        self.scan()

        text = self.client.get(f"{BASE}/prompt", headers=self.h()).text
        waiting = text.split("## Fixed in code, not deployed yet", 1)[1].split(
            "\n## ", 1
        )[0]

        self.assertIn(
            f"{AXIOS} (axios, high): demo: released in v1.1.0: deploy it to prod",
            waiting,
        )
        todo = text.split("## Vulnerabilities to fix", 1)[1].split("\n## ", 1)[0]
        self.assertNotIn(AXIOS, todo)
