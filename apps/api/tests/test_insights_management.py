"""The management insights: each formula over fixtures, the period math, and what each role sees."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace

from app.services.insights import metrics as m
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

AT = datetime(2026, 11, 27, 12, 0, 0)
DAY = 86400.0


def deploy(status, days, app="a1", stage="prod", release=None):
    at = AT - timedelta(days=days)

    return SimpleNamespace(
        app_id=app,
        stage=stage,
        status=status,
        release_id=release,
        started_at=at,
        finished_at=at,
    )


def pull(
    head="feature/1-x",
    base="develop",
    merged=4,
    created=6,
    commit=7,
    review=5,
    approved=True,
    read=True,
    app="a1",
):
    def ago(days):
        return None if days is None else AT - timedelta(days=days)

    return SimpleNamespace(
        app_id=app,
        head=head,
        base=base,
        state="merged" if merged is not None else "open",
        merged_at=ago(merged),
        created_at=ago(created),
        first_commit_at=ago(commit),
        first_review_at=ago(review),
        approved=approved,
        reviewed_at=AT if read else None,
        title="t",
        author="ada",
    )


class PeriodTest(unittest.TestCase):
    def test_the_period_and_the_one_before_it(self):
        current, previous = m.windows(30, AT)

        self.assertEqual(current.start, AT - timedelta(days=30))
        self.assertEqual(current.end, AT)
        self.assertEqual(previous.start, AT - timedelta(days=60))
        self.assertEqual(previous.end, current.start)
        self.assertEqual(current.days, 30)
        self.assertTrue(current.holds(AT - timedelta(days=30)))
        self.assertFalse(current.holds(AT))
        self.assertFalse(previous.holds(current.start))

    def test_twelve_mondays_the_current_week_last(self):
        weeks = m.week_starts(AT)

        self.assertEqual(len(weeks), 12)
        self.assertEqual(weeks[-1].isoformat(), "2026-11-23")
        self.assertEqual(weeks[0].isoformat(), "2026-09-07")
        self.assertTrue(all(w.weekday() == 0 for w in weeks))

    def test_delta_is_only_known_when_both_sides_are(self):
        self.assertEqual(m.delta(3, 1), 2)
        self.assertIsNone(m.delta(None, 1))
        self.assertIsNone(m.delta(3, None))


class DeliveryFormulaTest(unittest.TestCase):
    def test_change_failure_rate_counts_failed_and_rolled_back_over_every_counted_deploy(
        self,
    ):
        window, _ = m.windows(7, AT)
        rows = [
            deploy("success", 1),
            deploy("verified", 2),
            deploy("failure", 3),
            deploy("rolled_back", 4),
            deploy("aborted", 2),
            deploy("running", 1),
            deploy("success", 9),
        ]
        counted = m.counted(rows, window)

        self.assertEqual(len(counted), 4)
        self.assertEqual(m.change_failure_rate(counted), 0.5)
        self.assertIsNone(m.change_failure_rate([]))

    def test_time_to_restore_runs_from_the_first_failure_to_the_next_shipped_deploy_of_the_scope(
        self,
    ):
        window, _ = m.windows(7, AT)
        rows = [
            deploy("failure", 5),
            deploy("failure", 4.5),
            deploy("success", 4),
            deploy("failure", 3, stage="staging"),
            deploy("failure", 2, app="a2"),
            deploy("failure", 1),
        ]

        self.assertEqual(
            [seconds for at, seconds in m.restores(rows) if window.holds(at)], [DAY]
        )

    def test_lead_time_runs_from_the_first_commit_of_the_release_to_its_first_prod_deploy(
        self,
    ):
        releases = [
            SimpleNamespace(
                id="r1",
                app_id="a1",
                component="",
                published_at=AT - timedelta(days=20),
                draft=False,
            ),
            SimpleNamespace(
                id="r2",
                app_id="a1",
                component="",
                published_at=AT - timedelta(days=3),
                draft=False,
            ),
        ]
        pulls = [
            pull(merged=4, commit=7),
            pull(merged=3.5, commit=6, created=5, review=None, approved=False),
            pull(head="release/1.1.0", base="main", merged=3.2, commit=30),
            pull(merged=21, commit=25),
        ]
        carried = m.release_pulls(releases, pulls)
        first = m.first_shipped(
            [
                deploy("success", 2, release="r2"),
                deploy("success", 1, release="r2"),
                deploy("failure", 2.5, release="r2"),
            ]
        )
        window, _ = m.windows(7, AT)
        shipped = m.shipped_in(first, carried, window)

        self.assertEqual(len(carried["r2"]), 2)
        self.assertEqual(len(carried["r1"]), 1)
        self.assertEqual(first["r2"], ("a1", AT - timedelta(days=2)))
        self.assertEqual(m.lead_seconds(shipped), [5 * DAY])

    def test_releases_whose_pull_requests_were_not_read_have_no_lead_time(self):
        shipped = [m.Shipped("a1", AT, (pull(read=False),))]

        self.assertEqual(m.lead_seconds(shipped), [])
        self.assertEqual(m.stages(shipped), {s: None for s in m.STAGES})

    def test_lead_time_by_stage(self):
        shipped = [
            m.Shipped(
                "a1",
                AT - timedelta(days=2),
                (pull(merged=4, created=6, commit=7, review=5),),
            ),
            m.Shipped(
                "a1",
                AT - timedelta(days=2),
                (pull(merged=4, created=6, commit=7, review=None),),
            ),
        ]

        found = m.stages(shipped)

        self.assertEqual(found["code_to_pr"], DAY)
        self.assertEqual(found["review_wait"], DAY / 2)
        self.assertEqual(found["ci_and_merge"], 1.5 * DAY)
        self.assertEqual(found["merge_to_prod"], 2 * DAY)

    def test_dora_tiers(self):
        self.assertEqual(
            [m.frequency_tier(v) for v in (2, 1, 0.2, 1 / 7, 0.05, 0.01, None)],
            ["elite", "elite", "high", "high", "medium", "low", None],
        )
        self.assertEqual(
            [
                m.lead_time_tier(v)
                for v in (3600, DAY, 6 * DAY, 7 * DAY, 29 * DAY, 30 * DAY)
            ],
            ["elite", "high", "high", "medium", "medium", "low"],
        )
        self.assertEqual(
            [m.failure_tier(v) for v in (0, 0.15, 0.2, 0.3, 0.45, 0.5)],
            ["elite", "elite", "high", "high", "medium", "low"],
        )
        self.assertEqual(
            [m.restore_tier(v) for v in (60, 3600, 23 * 3600, DAY, 6 * DAY, 7 * DAY)],
            ["elite", "high", "high", "medium", "medium", "low"],
        )

    def test_ci_health(self):
        def run(n, status, branch="main", duration=1000):
            return SimpleNamespace(
                number=n,
                status=status,
                branch=branch,
                duration_ms=duration,
                started_at=AT - timedelta(hours=10 - n),
            )

        rows = [
            run(1, "success"),
            run(2, "failure"),
            run(3, "unstable"),
            run(4, "success", duration=3000),
            run(5, "failure"),
            run(6, "failure", branch="feature/2-x"),
            run(7, "running", duration=None),
        ]

        found = m.ci_health(rows, "main")

        self.assertEqual(found["runs"], 6)
        self.assertEqual(found["success_rate"], 2 / 6)
        self.assertEqual(found["median_duration_ms"], 1000)
        self.assertEqual(found["default_branch_red"], 2)
        self.assertIsNone(m.ci_health([], "main")["success_rate"])

    def test_gitflow_and_conventional_commits(self):
        pulls = [
            pull(head="feature/1-x", base="develop"),
            pull(head="feature/2-x", base="main"),
            pull(head="wip", base="develop"),
            pull(head="release/1.0.0", base="main"),
        ]

        self.assertEqual(m.gitflow_share(pulls, "main", True), (2, 4))
        self.assertEqual(
            m.conventional_share(
                ["feat: x", "fix(api): y", "update stuff", "Merge branch 'x'", ""]
            ),
            (3, 4),
        )


class RiskFormulaTest(unittest.TestCase):
    def finding(
        self,
        vuln,
        severity,
        days,
        fixed=None,
        kind="scope",
        name="prod",
        dev=False,
        package="lodash",
    ):
        return SimpleNamespace(
            app_id="a1",
            vuln_id=vuln,
            severity=severity,
            package=package,
            package_version="1.0.0",
            fix="1.0.1",
            ref_kind=kind,
            ref_name=name,
            dev=dev,
            first_seen_at=AT - timedelta(days=days),
            fixed_at=None if fixed is None else AT - timedelta(days=fixed),
        )

    def test_pairs_keep_runtime_findings_of_production_scopes(self):
        rows = [
            self.finding("V1", "critical", 10),
            self.finding("V1", "critical", 9, kind="branch", name="main"),
            self.finding("V2", "high", 3),
            self.finding("V2", "high", 3, kind="branch", name="main", fixed=1),
            self.finding("V3", "low", 3, dev=True),
            self.finding("V4", "medium", 3, name="staging"),
        ]

        pairs = {p.vuln_id: p for p in m.vuln_pairs(rows, {"a1": {"prod"}})}

        self.assertEqual(sorted(pairs), ["V1", "V2"])
        self.assertTrue(pairs["V1"].branch_open)
        self.assertFalse(pairs["V2"].branch_open)
        self.assertTrue(pairs["V1"].overdue(AT))
        self.assertFalse(pairs["V2"].overdue(AT))

    def test_sla_critical_seven_days_high_thirty(self):
        rows = [
            self.finding("C1", "critical", 6, fixed=1),
            self.finding("C2", "critical", 20, fixed=2),
            self.finding("C3", "critical", 8),
            self.finding("H1", "high", 40, fixed=3),
            self.finding("H2", "high", 31),
            self.finding("H3", "high", 30),
        ]
        pairs = m.vuln_pairs(rows, {"a1": {"prod"}})
        window, _ = m.windows(7, AT)

        found = {s["severity"]: s for s in m.sla(pairs, window, AT)}

        self.assertEqual(
            found["critical"],
            {
                "severity": "critical",
                "days": 7,
                "fixed": 2,
                "within": 1,
                "open": 1,
                "overdue": 1,
            },
        )
        self.assertEqual(
            found["high"],
            {
                "severity": "high",
                "days": 30,
                "fixed": 1,
                "within": 0,
                "open": 2,
                "overdue": 1,
            },
        )

    def test_aging_buckets(self):
        rows = [
            self.finding(f"V{d}", "medium", d) for d in (0, 7, 8, 30, 31, 90, 91, 400)
        ]
        rows.append(self.finding("F", "medium", 50, fixed=1))

        found = m.aging(m.vuln_pairs(rows, {"a1": {"prod"}}), AT)

        self.assertEqual(
            found,
            [
                {"bucket": "0-7", "count": 2},
                {"bucket": "8-30", "count": 2},
                {"bucket": "31-90", "count": 2},
                {"bucket": "90+", "count": 2},
            ],
        )

    def test_health(self):
        self.assertEqual(m.health(1, 1, 0.0, 0), "at_risk")
        self.assertEqual(m.health(0, 0, 0.31, 0), "at_risk")
        self.assertEqual(m.health(0, 1, 0.0, 0), "attention")
        self.assertEqual(m.health(0, 0, 0.2, 0), "attention")
        self.assertEqual(m.health(0, 0, None, 1), "attention")
        self.assertEqual(m.health(0, 0, 0.1, 0), "healthy")


class InsightsCase(GateCase):
    def setUp(self):
        super().setUp()
        from app.services import insights
        from app.services.insights import management

        insights.clear_cache()
        self.addCleanup(insights.clear_cache)
        self.patch(management, "now", lambda: AT)
        self.register()
        self.scopes("prod")
        self.seed()

    def seed(self):
        from app.core.db.models import (
            CiRun,
            Deployment,
            PullRequest,
            VulnerabilityFinding,
        )
        from app.repositories.releases import ReleaseStore

        def ago(days):
            return AT - timedelta(days=days)

        with self.app.state.db.session() as s:
            store = ReleaseStore(s)
            r1 = store.ensure("a1", "v1.0.0", "git", published_at=ago(20))
            r2 = store.ensure("a1", "v1.1.0", "git", published_at=ago(3))
            s.flush()

            for i, (status, days, release) in enumerate(
                [
                    ("verified", 2, r2.id),
                    ("failure", 5, r1.id),
                    ("success", 4, r1.id),
                    ("success", 10, r1.id),
                    ("success", 19, r1.id),
                ]
            ):
                s.add(
                    Deployment(
                        id=f"d{i}",
                        app_id="a1",
                        target="lambda",
                        kind="aws/lambda",
                        stage="prod",
                        version="1",
                        release_id=release,
                        status=status,
                        executor="platform",
                        external_ref=f"job-{i}",
                        started_at=ago(days),
                        finished_at=ago(days),
                    )
                )

            s.add(
                PullRequest(
                    id="pr1",
                    app_id="a1",
                    number=1,
                    title="Add x",
                    url="u",
                    author="ada",
                    head="feature/1-x",
                    base="main",
                    state="merged",
                    draft=False,
                    created_at=ago(6),
                    updated_at=ago(4),
                    merged_at=ago(4),
                    source="github",
                    first_commit_at=ago(7),
                    first_review_at=ago(5),
                    approved=True,
                    reviewed_at=ago(1),
                )
            )
            s.add(
                PullRequest(
                    id="pr2",
                    app_id="a1",
                    number=2,
                    title="Bump lodash",
                    url="u",
                    author="dependabot[bot]",
                    head="dependabot/npm/lodash",
                    base="main",
                    state="open",
                    draft=False,
                    created_at=ago(1),
                    updated_at=ago(1),
                    source="github",
                )
            )

            for n, status in enumerate(["success", "failure", "success", "failure"], 1):
                s.add(
                    CiRun(
                        id=f"c{n}",
                        app_id="a1",
                        source="github_actions",
                        number=n,
                        status=status,
                        branch="main",
                        started_at=ago(6 - n),
                        duration_ms=60000 * n,
                    )
                )

            def finding(
                vuln, severity, days, package, kind="scope", name="prod", fixed=None
            ):
                s.add(
                    VulnerabilityFinding(
                        id=f"{vuln}-{kind}",
                        app_id="a1",
                        ref_kind=kind,
                        ref_name=name,
                        ref=name,
                        version="1.1.0" if kind == "scope" else None,
                        ecosystem="npm",
                        package=package,
                        package_version="1.0.0",
                        dev=False,
                        vuln_id=vuln,
                        osv_id=vuln,
                        severity=severity,
                        fix="1.0.1",
                        first_seen_at=ago(days),
                        last_seen_at=AT,
                        fixed_at=None if fixed is None else ago(fixed),
                    )
                )

            finding("GHSA-crit", "critical", 10, "minimist")
            finding("GHSA-crit", "critical", 10, "minimist", kind="branch", name="main")
            finding("GHSA-high", "high", 3, "lodash")
            finding(
                "GHSA-high", "high", 3, "lodash", kind="branch", name="main", fixed=1
            )
            finding("GHSA-old", "critical", 6, "axios", fixed=1)

    def get(self, **query):
        params = {"period": 7, **query}
        res = self.client.get("/api/v1/insights", params=params, headers=self.h())

        return res

    def body(self, **query):
        res = self.get(**query)
        assert res.status_code == 200, res.text

        return res.json()


@unittest.skipUnless(TestClient, "fastapi is not installed")
class InsightsApiTest(InsightsCase):
    def test_overview_kpis_and_deltas(self):
        body = self.body(section="overview")
        kpis = body["overview"]["kpis"]

        self.assertEqual(body["period"], 7)
        self.assertEqual(
            kpis["deploys"], {"value": 3, "previous": 1, "delta": 2, "total": None}
        )
        self.assertAlmostEqual(kpis["change_failure_rate"]["value"], 1 / 3)
        self.assertEqual(kpis["change_failure_rate"]["previous"], 0)
        self.assertEqual(kpis["lead_time"]["value"], 5 * DAY)
        self.assertEqual(kpis["time_to_restore"]["value"], DAY)
        self.assertEqual(kpis["open_vulnerabilities"]["value"], 2)
        self.assertEqual(kpis["open_vulnerabilities"]["previous"], 1)
        self.assertEqual(kpis["apps_on_platform"]["total"], 1)
        self.assertEqual(len(body["overview"]["weekly"]), 12)
        self.assertEqual(sum(w["failed"] for w in body["overview"]["weekly"]), 1)
        self.assertEqual(body["collecting"], [])

    def test_overview_attention_and_scorecard(self):
        overview = self.body(section="overview")["overview"]
        overdue = overview["attention"]["overdue_critical"]
        row = overview["projects"]["items"][0]

        self.assertEqual(overdue["total"], 1)
        self.assertEqual(overdue["items"][0]["package"], "minimist")
        self.assertEqual(overdue["items"][0]["open_days"], 10)
        self.assertEqual(overview["attention"]["stalled_releases"]["days"], 7)
        self.assertEqual(
            (
                row["project"],
                row["health"],
                row["critical"],
                row["high"],
                row["deploys"],
            ),
            ("Web", "at_risk", 1, 1, 3),
        )
        self.assertEqual(overview["projects"]["total"], 1)
        self.assertEqual(row["gitflow"], 1.0)

    def test_delivery(self):
        delivery = self.body(section="delivery")["delivery"]
        dora = delivery["dora"]
        ci = delivery["ci"]["items"][0]

        self.assertAlmostEqual(dora["deploy_frequency"]["value"], 3 / 7)
        self.assertEqual(dora["deploy_frequency"]["tier"], "high")
        self.assertEqual(dora["lead_time"]["tier"], "high")
        self.assertEqual(dora["change_failure_rate"]["tier"], "medium")
        self.assertEqual(dora["time_to_restore"]["tier"], "medium")
        self.assertEqual(len(dora["lead_time"]["weeks"]), 12)
        self.assertEqual(
            delivery["stages"],
            {
                "code_to_pr": DAY,
                "review_wait": DAY,
                "ci_and_merge": DAY,
                "merge_to_prod": 2 * DAY,
            },
        )
        self.assertEqual(delivery["cadence"][0]["count"], 2)
        self.assertEqual(
            (
                ci["runs"],
                ci["success_rate"],
                ci["default_branch_red"],
                ci["open_pull_requests"],
            ),
            (4, 0.5, 2, 1),
        )
        self.assertEqual(ci["median_duration_ms"], 150000)

    def test_risk(self):
        risk = self.body(section="risk")["risk"]
        rows = {v["package"]: v for v in risk["vulnerabilities"]["items"]}
        sla = {s["severity"]: s for s in risk["sla"]}

        self.assertEqual(
            risk["severity"], {"critical": 1, "high": 1, "medium": 0, "low": 0}
        )
        self.assertEqual(
            (
                sla["critical"]["fixed"],
                sla["critical"]["within"],
                sla["critical"]["overdue"],
            ),
            (1, 1, 1),
        )
        self.assertEqual(risk["aging"][0], {"bucket": "0-7", "count": 1})
        self.assertEqual(risk["aging"][1], {"bucket": "8-30", "count": 1})
        self.assertEqual(rows["minimist"]["state"], "overdue")
        self.assertEqual(rows["lodash"]["state"], "pr_open")
        self.assertEqual(rows["lodash"]["versions"], ["1.0.0"])
        self.assertFalse(risk["vulnerabilities"]["redacted"])
        self.assertEqual(
            risk["governance"]["deploy_by_tag"], {"count": 3, "total": 3, "share": 1.0}
        )
        self.assertEqual(
            risk["governance"]["reviewed"], {"count": 1, "total": 1, "share": 1.0}
        )
        self.assertEqual(risk["governance"]["with_ci"]["total"], 1)
        self.assertIsNotNone(risk["by_team"])

    def test_the_risk_table_pages(self):
        page = self.body(section="risk", per_page=1, page=2)["risk"]["vulnerabilities"]

        self.assertEqual(
            (page["total"], page["page"], page["per_page"], len(page["items"])),
            (2, 2, 1, 1),
        )

    def test_review_figures_say_collecting_until_a_pull_request_is_read(self):
        from app.core.db.models import PullRequest

        with self.app.state.db.session() as s:
            s.get(PullRequest, "pr1").reviewed_at = None

        body = self.body(section="overview")

        self.assertEqual(body["collecting"], ["lead_time", "stages", "reviewed"])
        self.assertIsNotNone(body["collecting_since"])
        self.assertIsNone(body["overview"]["kpis"]["lead_time"]["value"])

    def test_wrong_period_section_and_scope(self):
        self.assertEqual(self.get(period=14).status_code, 400)
        self.assertEqual(self.get(section="people").status_code, 400)
        self.assertEqual(self.get(scope="team").status_code, 400)
        self.assertEqual(self.get(scope="project").status_code, 400)

    def test_the_project_scope(self):
        body = self.body(section="overview", scope="project", id="p1")

        self.assertEqual(body["project_id"], "p1")
        self.assertEqual(body["overview"]["projects"]["items"][0]["project_id"], "p1")


@unittest.skipUnless(TestClient, "fastapi is not installed")
class InsightsVisibilityTest(InsightsCase):
    def org_role(self, role):
        from app.core.db.models import Member

        with self.app.state.db.session() as s:
            s.query(Member).update({"role": role})

    def risk(self, **query):
        return self.body(section="risk", **query)["risk"]

    def test_owner_and_admin_see_every_project_packages_and_teams_compared(self):
        for role in ("owner", "admin"):
            self.org_role(role)
            from app.services import insights

            insights.clear_cache()
            risk = self.risk()

            self.assertEqual(risk["vulnerabilities"]["total"], 2, role)
            self.assertIsNotNone(risk["vulnerabilities"]["items"][0]["package"], role)
            self.assertIsInstance(risk["by_team"], list, role)

    def test_team_roles_see_the_teams_projects_without_the_team_comparison(self):
        for role in ("maintainer", "deployer", "developer"):
            from app.services import insights

            insights.clear_cache()
            self.team_role(role)
            risk = self.risk()

            self.assertEqual(risk["vulnerabilities"]["total"], 2, role)
            self.assertEqual(
                risk["vulnerabilities"]["items"][0]["package"], "minimist", role
            )
            self.assertIsNone(risk["by_team"], role)

    def test_a_viewer_sees_counts_and_sla_without_package_or_version(self):
        self.team_role("viewer")
        risk = self.risk()
        overdue = self.body(section="overview")["overview"]["attention"][
            "overdue_critical"
        ]["items"][0]

        self.assertEqual(risk["severity"]["critical"], 1)
        self.assertEqual(risk["vulnerabilities"]["total"], 2)
        self.assertTrue(risk["vulnerabilities"]["redacted"])

        for item in [*risk["vulnerabilities"]["items"], overdue]:
            self.assertIsNone(item["package"])
            self.assertIsNone(item["versions"])
            self.assertIsNone(item["vuln_id"])
            self.assertIsNotNone(item["severity"])

        self.assertEqual({s["severity"] for s in risk["sla"]}, {"critical", "high"})
        self.assertIsNone(risk["by_team"])

    def test_a_member_outside_the_owning_team_gets_404_and_sees_nothing(self):
        from app.core.db.models import Project

        with self.app.state.db.session() as s:
            s.add(
                Project(
                    id="p2", organization_id=self.org["id"], name="Other", slug="other"
                )
            )

        self.team_role("developer", project_id="p2")

        self.assertEqual(
            self.get(section="risk", scope="project", id="p1").status_code, 404
        )
        overview = self.body(section="overview")["overview"]
        self.assertEqual(
            [r["project_id"] for r in overview["projects"]["items"]], ["p2"]
        )
        self.assertEqual(self.risk()["vulnerabilities"]["total"], 0)

    def test_a_project_without_a_team_is_only_for_owner_and_admin(self):
        self.org_role("member")

        self.assertEqual(
            self.get(section="overview", scope="project", id="p1").status_code, 404
        )
        self.assertEqual(
            self.body(section="overview")["overview"]["projects"]["total"], 0
        )
