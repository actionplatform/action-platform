"""The project's security endpoints: grouped vulnerabilities in fix-first order, filters and pages, the per-app matrix, the trend, scanning now and accepting a risk, and who may do each."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from app.services.jobs.kinds import Kind
from tests.support import seat_everywhere
from tests.test_security_scan import LOCK, SecurityCase

BASE = "/api/v1/projects/p1/security"


class SecurityApiTest(SecurityCase):
    def role(self, role: str) -> None:
        with self.app.state.db.session() as s:
            seat_everywhere(s, role)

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
                    "status": "open",
                    "release": None,
                    "deploy_to": [],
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
        self.assertEqual(
            body["filters"], {"all": 2, "prod": 1, "fixable": 1, "fixed": 0}
        )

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
            job = s.query(Job).filter(Job.kind == Kind.SECURITY_SCAN).one()
            self.assertEqual((job.app_id, job.priority), ("a1", 2))

        self.assertTrue(self.client.get(BASE, headers=self.h()).json()["scanning"])

    def test_scan_state_is_idle_then_scanning_then_finished(self):
        idle = self.client.get(f"{BASE}/scan", headers=self.h()).json()

        self.assertEqual(idle, {"scanning": False, "scanned_at": None})

        self.client.post(f"{BASE}/scan", headers=self.h())

        queued = self.client.get(f"{BASE}/scan", headers=self.h()).json()

        self.assertTrue(queued["scanning"])

    def test_scan_state_reports_when_the_last_scan_finished(self):
        self.prepared()

        state = self.client.get(f"{BASE}/scan", headers=self.h()).json()
        report = self.client.get(BASE, headers=self.h()).json()

        self.assertIsNotNone(state["scanned_at"])
        self.assertEqual(
            state, {"scanning": report["scanning"], "scanned_at": report["scanned_at"]}
        )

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


class FixPromptTest(SecurityCase):
    def prepared(self) -> None:
        SecurityApiTest.prepared(self)

    def role(self, role: str) -> None:
        SecurityApiTest.role(self, role)

    def prompt(self, query: str = "", accept: str = "text/markdown"):
        return self.client.get(
            f"{BASE}/prompt{query}", headers={**self.h(), "Accept": accept}
        )

    def test_markdown_has_every_section(self):
        self.prepared()

        res = self.prompt()
        text = res.text

        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.headers["content-type"].startswith("text/markdown"))

        for heading in (
            "## Goal",
            "## Context",
            "## Apps",
            "## Vulnerabilities to fix",
            "## How to fix",
            "## Rules you must follow",
            "## Verification",
            "## Final checklist",
        ):
            self.assertIn(heading, text)

        self.assertIn("Fix 2 vulnerabilities (1 critical, 1 high) in 1 app", text)
        self.assertIn("`demo`", text)
        self.assertIn("### 1. CVE-2026-31201: axios (npm), high", text)
        self.assertIn("Fixed in: 1.21.0", text)
        self.assertIn("Also known as: GHSA-wf5p-g6vw-rhxx", text)
        self.assertIn("transitive via axios 1.6.8 → follow-redirects 1.15.5", text)
        self.assertIn("no fixed version exists", text)
        self.assertIn("prod 1.0.0 (production)", text)
        self.assertIn("Integration branch (base of your branch and PR): `main`", text)
        self.assertIn("npm install", text)
        self.assertNotIn("poetry", text)
        self.assertIn("Never commit directly to `develop`, `main`, `master`", text)
        self.assertIn("`bugfix` or `chore`", text)
        self.assertIn("No attribution lines", text)
        self.assertLess(text.index("CVE-2026-31201"), text.index("GHSA-cxjh-pqwp-8mfp"))

    def test_the_brief_opens_each_issue_through_the_platform(self):
        self.prepared()

        text = self.prompt().text

        self.assertIn("open it with the `create_issue` tool", text)
        self.assertIn("if your client lists that tool", text)
        self.assertIn("the `code` you pass to `start_branch`", text)
        self.assertRegex(text, r"- Platform app id: `[^`]+`\.")

    def test_the_brief_starts_with_the_platform_fix_pull_request(self):
        self.prepared()

        text = self.prompt().text

        self.assertIn("## Fastest path: the platform's fix pull request", text)
        self.assertIn("- `open_security_fix_pr`: start here", text)
        self.assertIn("it needs no issue and no branch from you", text)
        self.assertIn("`bugfix/<date>-security-<slug>`", text)
        self.assertLess(
            text.index("`open_security_fix_pr`: start here"),
            text.index("`create_issue`"),
        )

    def test_json_when_accepted(self):
        self.prepared()

        body = self.prompt(accept="application/json").json()

        self.assertEqual(set(body), {"markdown"})
        self.assertIn("## Goal", body["markdown"])

    def test_filters_one_vulnerability_and_one_app(self):
        self.prepared()

        prod = self.prompt("?filter=prod").text
        fixable = self.prompt("?filter=fixable").text
        single = self.prompt("?vuln=GHSA-wf5p-g6vw-rhxx").text
        app = self.prompt("?app=a1").text

        self.assertIn("running in production", prod)
        self.assertIn("Fix 1 vulnerability (1 high)", prod)
        self.assertNotIn("GHSA-cxjh-pqwp-8mfp", prod)
        self.assertIn("have a fixed version", fixable)
        self.assertNotIn("GHSA-cxjh-pqwp-8mfp", fixable)
        self.assertIn("vulnerability GHSA-wf5p-g6vw-rhxx", single)
        self.assertIn("Fix 1 vulnerability", single)
        self.assertNotIn("GHSA-cxjh-pqwp-8mfp", single)
        self.assertIn("app demo", app)
        self.assertEqual(self.prompt("?vuln=nope").status_code, 404)
        self.assertEqual(self.prompt("?app=nope").status_code, 404)
        self.assertEqual(self.prompt("?filter=nope").status_code, 422)

    def test_accepted_risks_are_listed_apart(self):
        self.prepared()
        self.role("admin")
        self.client.post(
            f"{BASE}/risks",
            json={"vuln_id": "GHSA-cxjh-pqwp-8mfp", "reason": "build only"},
            headers=self.h(),
        )

        text = self.prompt().text

        self.assertIn("Fix 1 vulnerability (1 high)", text)
        self.assertIn("## Accepted risks (do not change)", text)
        accepted = text.split("## Accepted risks (do not change)")[1].split("## How")[0]
        self.assertIn("GHSA-cxjh-pqwp-8mfp", accepted)
        self.assertNotIn("### 2.", text)

    def test_the_integration_branch_is_develop_when_the_repo_has_it(self):
        from app.repositories.workspace.snapshots import SnapshotStore

        self.prepared()

        SnapshotStore(self.app.state.db).set(
            self.registry_id, {"branches": [{"name": "develop"}, {"name": "main"}]}
        )

        text = self.prompt().text

        self.assertIn(
            "Integration branch (base of your branch and PR): `develop`", text
        )

    def test_viewers_read_it_and_an_empty_project_says_so(self):
        self.role("viewer")

        res = self.prompt()

        self.assertEqual(res.status_code, 200)
        self.assertIn("Nothing to fix", res.text)
        self.assertEqual(
            self.client.get(
                "/api/v1/projects/nope/security/prompt", headers=self.h()
            ).status_code,
            404,
        )

    def test_many_vulnerabilities_are_grouped_by_package(self):
        from app.core.db.models import VulnerabilityFinding
        from app.core.shared.clock import now

        self.prepared()

        with self.app.state.db.session() as s:
            for n in range(60):
                s.add(
                    VulnerabilityFinding(
                        id=f"f{n}",
                        app_id="a1",
                        ref_kind="branch",
                        ref_name="main",
                        ref="main",
                        ecosystem="npm",
                        package=f"lib{n // 2}",
                        package_version="1.0.0",
                        direct=True,
                        vuln_id=f"CVE-2026-{n:04d}",
                        osv_id=f"CVE-2026-{n:04d}",
                        severity="medium",
                        fix="2.0.0",
                        first_seen_at=now(),
                        last_seen_at=now(),
                    )
                )

        text = self.prompt().text

        self.assertIn("62 vulnerabilities in 32 packages", text)
        self.assertIn("The first 20 packages (39 vulnerabilities) are in full", text)
        self.assertIn("### Remaining packages", text)
        self.assertIn(
            "| lib29 | npm | unknown | 2.0.0 | medium | CVE-2026-0058, CVE-2026-0059 |",
            text,
        )
        self.assertIn("### 1. axios (npm)", text)
        full = text.split("### Remaining packages")[0]
        self.assertEqual(full.count("- CVE-2026-"), 39)
        self.assertLess(len(text.splitlines()), 400)
