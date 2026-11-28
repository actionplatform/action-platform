"""The project's security endpoints: grouped vulnerabilities in fix-first order, filters and pages, the per-app matrix, the trend, scanning now and accepting a risk, and who may do each."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from tests.test_security_scan import LOCK, SecurityCase

BASE = "/api/v1/projects/p1/security"


class SecurityApiTest(SecurityCase):
    def role(self, role: str) -> None:
        from app.core.db.models import Member

        with self.app.state.db.session() as s:
            s.query(Member).update({"role": role})

    def prepared(self) -> None:
        self.scopes("prod", "dev")
        self.deploy("prod", "v1.0.0", datetime(2026, 11, 1))
        self.host.refs["v1.0.0"] = {
            "package-lock.json": json.dumps(
                {
                    **LOCK,
                    "packages": {
                        "": {"dependencies": {"axios": "^1"}},
                        "node_modules/axios": {"version": "1.6.8"},
                    },
                }
            ),
            "package.json": "{}",
        }
        self.scan()

    def test_never_scanned(self):
        body = self.client.get(BASE, headers=self.h()).json()

        self.assertIsNone(body["scanned_at"])
        self.assertFalse(body["scanning"])
        self.assertEqual(body["items"], [])
        self.assertEqual(body["summary"]["total"], 0)
        self.assertIsNone(body["summary"]["median_days_to_fix"])
        self.assertEqual((body["total"], body["page"], body["per_page"]), (0, 1, 25))

    def test_grouped_in_fix_first_order(self):
        from app.core.db.models import PullRequest

        self.prepared()

        with self.app.state.db.session() as s:
            s.add(
                PullRequest(
                    id="pr1",
                    app_id="a1",
                    number=74,
                    title="Bump axios from 1.6.8 to 1.21.0",
                    url="https://github.com/acme/demo/pull/74",
                    author="dependabot[bot]",
                    head="dependabot/npm_and_yarn/axios-1.21.0",
                    base="main",
                    state="open",
                    created_at=datetime(2026, 11, 2),
                    updated_at=datetime(2026, 11, 2),
                    source="github",
                )
            )

        body = self.client.get(BASE, headers=self.h()).json()

        self.assertIsNotNone(body["scanned_at"])
        self.assertEqual(
            [i["id"] for i in body["items"]], ["CVE-2026-31201", "GHSA-cxjh-pqwp-8mfp"]
        )
        axios, redirects = body["items"]
        self.assertTrue(axios["in_production"])
        self.assertEqual(axios["fixed_in"], "1.21.0")
        self.assertEqual(axios["severity"], "high")
        self.assertEqual(axios["aliases"], ["GHSA-wf5p-g6vw-rhxx"])
        self.assertEqual(axios["versions"], ["1.6.8"])
        self.assertTrue(axios["direct"])
        self.assertEqual(
            axios["apps"],
            [
                {
                    "app_id": "a1",
                    "name": "demo",
                    "refs": [
                        {"kind": "branch", "name": "main", "version": None},
                        {"kind": "scope", "name": "prod", "version": "1.0.0"},
                    ],
                    "path": ["axios 1.6.8"],
                    "fix_pr": {
                        "number": 74,
                        "url": "https://github.com/acme/demo/pull/74",
                    },
                }
            ],
        )
        self.assertFalse(redirects["in_production"])
        self.assertIsNone(redirects["fixed_in"])
        self.assertEqual(redirects["severity"], "critical")
        self.assertEqual(redirects["cvss"], 9.8)
        self.assertEqual(
            redirects["apps"][0]["path"], ["axios 1.6.8", "follow-redirects 1.15.5"]
        )
        self.assertEqual(
            body["summary"],
            {
                "critical": 1,
                "high": 1,
                "medium": 0,
                "low": 0,
                "total": 2,
                "in_production": 1,
                "fixable": 1,
                "median_days_to_fix": None,
            },
        )
        self.assertEqual(body["filters"], {"all": 2, "prod": 1, "fixable": 1})

    def test_filters_and_pages(self):
        self.prepared()

        prod = self.client.get(f"{BASE}?filter=prod", headers=self.h()).json()
        page = self.client.get(f"{BASE}?per_page=1&page=2", headers=self.h()).json()

        self.assertEqual([i["id"] for i in prod["items"]], ["CVE-2026-31201"])
        self.assertEqual(prod["total"], 1)
        self.assertEqual([i["id"] for i in page["items"]], ["GHSA-cxjh-pqwp-8mfp"])
        self.assertEqual((page["total"], page["page"], page["per_page"]), (2, 2, 1))
        self.assertEqual(
            self.client.get(f"{BASE}?filter=nope", headers=self.h()).status_code, 422
        )

    def test_apps_matrix(self):
        self.prepared()

        body = self.client.get(f"{BASE}/apps", headers=self.h()).json()

        self.assertEqual(
            body["items"][0] | {"scanned_at": None},
            {
                "app_id": "a1",
                "name": "demo",
                "critical": 1,
                "high": 1,
                "medium": 0,
                "low": 0,
                "production": {"scope": "prod", "version": "1.0.0"},
                "sources": ["osv"],
                "scanned_at": None,
                "error": None,
            },
        )

    def test_trend_counts_opened_and_fixed_per_week(self):
        from app.core.db.models import VulnerabilityFinding
        from app.core.shared.clock import now

        self.scan()

        with self.app.state.db.session() as s:
            row = s.query(VulnerabilityFinding).filter_by(package="axios").one()
            row.first_seen_at = now() - timedelta(days=10)
            row.fixed_at = now()

        body = self.client.get(f"{BASE}/trend?weeks=5", headers=self.h()).json()
        weeks = body["weeks"]

        self.assertEqual(len(weeks), 5)
        self.assertEqual(sum(w["opened"] for w in weeks), 2)
        self.assertEqual(weeks[-1]["fixed"], 1)
        self.assertEqual(
            self.client.get(BASE, headers=self.h()).json()["summary"][
                "median_days_to_fix"
            ],
            10,
        )

    def test_scan_now_queues_one_job_per_app(self):
        from app.core.db.models import Job

        res = self.client.post(f"{BASE}/scan", headers=self.h())

        self.assertEqual(res.status_code, 202)
        again = self.client.post(f"{BASE}/scan", headers=self.h()).json()
        self.assertEqual(again["jobs"], res.json()["jobs"])

        with self.app.state.db.session() as s:
            job = s.query(Job).filter(Job.kind == "security_scan").one()
            self.assertEqual((job.app_id, job.priority), ("a1", 2))

        self.assertTrue(self.client.get(BASE, headers=self.h()).json()["scanning"])

    def test_viewer_reads_developer_scans_admin_accepts(self):
        self.prepared()
        self.role("viewer")

        self.assertEqual(self.client.get(BASE, headers=self.h()).status_code, 200)
        self.assertEqual(
            self.client.post(f"{BASE}/scan", headers=self.h()).status_code, 403
        )

        self.role("developer")
        risk = {
            "vuln_id": "GHSA-cxjh-pqwp-8mfp",
            "reason": "build only",
            "until": "2099-12-31",
        }

        self.assertEqual(
            self.client.post(f"{BASE}/scan", headers=self.h()).status_code, 202
        )
        self.assertEqual(
            self.client.post(f"{BASE}/risks", json=risk, headers=self.h()).status_code,
            403,
        )

        self.role("admin")
        res = self.client.post(f"{BASE}/risks", json=risk, headers=self.h())

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(res.json()["by"], "Ana")
        item = self.client.get(BASE, headers=self.h()).json()["items"][1]
        self.assertEqual(
            item["accepted_risk"],
            {"reason": "build only", "until": "2099-12-31", "by": "Ana"},
        )

        gone = self.client.delete(f"{BASE}/risks/GHSA-cxjh-pqwp-8mfp", headers=self.h())

        self.assertEqual(gone.status_code, 204)
        self.assertEqual(
            self.client.delete(
                f"{BASE}/risks/GHSA-cxjh-pqwp-8mfp", headers=self.h()
            ).status_code,
            404,
        )
        self.assertIsNone(
            self.client.get(BASE, headers=self.h()).json()["items"][1]["accepted_risk"]
        )

    def test_a_risk_for_one_app_or_in_the_past_is_checked(self):
        self.role("admin")

        self.assertEqual(
            self.client.post(
                f"{BASE}/risks",
                json={"vuln_id": "X", "app_id": "nope", "reason": "r"},
                headers=self.h(),
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                f"{BASE}/risks",
                json={"vuln_id": "X", "reason": "r", "until": "2000-01-01"},
                headers=self.h(),
            ).status_code,
            400,
        )

    def test_another_project_is_not_found(self):
        self.assertEqual(
            self.client.get(
                "/api/v1/projects/nope/security", headers=self.h()
            ).status_code,
            404,
        )
