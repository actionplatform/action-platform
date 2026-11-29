"""The management insights stay linear on a large organization: every section over 4,000 rows per table within a fixed budget of Python calls."""

from __future__ import annotations

import cProfile
import pstats
import random
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace

from app.services.insights import Management, audience_of, metrics as m
from app.services.insights.management import Facts

AT = datetime(2026, 11, 27, 12, 0, 0)
PROJECTS = 60
APPS = 3
ROWS = 4000
CALLS = 400_000


def facts() -> tuple[Facts, list[SimpleNamespace]]:
    rnd = random.Random(1)
    projects = [
        SimpleNamespace(id=f"p{i}", name=f"P{i:03}", team_id=f"t{i % 8}")
        for i in range(PROJECTS)
    ]
    apps = [
        SimpleNamespace(
            id=f"{p.id}a{a}",
            project_id=p.id,
            registry_id=f"r-{p.id}-{a}",
            name=f"app{a}",
            reviews_since=None,
        )
        for p in projects
        for a in range(APPS)
    ]

    def ago() -> datetime:
        return AT - timedelta(hours=rnd.randint(0, 24 * 120))

    releases, deploys, pulls, runs, findings = [], [], [], [], []

    for i in range(ROWS):
        app = rnd.choice(apps).id
        at = ago()
        releases.append(
            SimpleNamespace(
                id=f"r{i}",
                app_id=app,
                tag=f"v{i}",
                component=None,
                published_at=at,
                draft=False,
                prerelease=False,
            )
        )
        deploys.append(
            SimpleNamespace(
                app_id=app,
                stage="production",
                status=rnd.choice(["success", "failure"]),
                release_id=f"r{i}",
                started_at=at,
                finished_at=at + timedelta(minutes=4),
            )
        )
        pulls.append(
            SimpleNamespace(
                app_id=app,
                head=rnd.choice(
                    [f"feature/{i}", f"bugfix/{20261100 + i % 30}-security-pkg{i % 9}"]
                ),
                base="develop",
                state=rnd.choice(["merged", "open"]),
                merged_at=at,
                created_at=at - timedelta(hours=9),
                first_commit_at=at - timedelta(hours=10),
                first_review_at=at - timedelta(hours=2),
                approved=True,
                reviewed_at=at,
                title=f"fix: bump pkg{i % 9}",
                author=rnd.choice(["ada", "dependabot[bot]"]),
            )
        )
        runs.append(
            SimpleNamespace(
                app_id=app,
                number=i,
                status="success",
                branch="main",
                started_at=at,
                duration_ms=1000,
            )
        )
        findings.append(
            SimpleNamespace(
                app_id=app,
                vuln_id=f"GHSA-{i}",
                ref_kind="scope",
                ref_name="production",
                dev=False,
                package=f"pkg{i % 9}",
                package_version="1.0",
                severity=rnd.choice(["critical", "high", "low"]),
                first_seen_at=at,
                fixed_at=None,
                fix="2.0",
            )
        )

    production = {a.id: {"production"} for a in apps}
    current, previous = m.windows(90, AT)

    return (
        Facts(
            at=AT,
            current=current,
            previous=previous,
            weeks=m.week_starts(AT),
            apps=apps,
            projects=projects,
            project_of={a.id: projects[int(a.project_id[1:])] for a in apps},
            production=production,
            prod_deploys=deploys,
            first=m.first_shipped(deploys),
            carried=m.release_pulls(releases, pulls),
            releases=releases,
            pulls=pulls,
            runs=runs,
            pairs=m.vuln_pairs(findings, production),
            findings=findings,
            fixing=set(),
            on_platform={a.id for a in apps[::2]},
            ci={a.id: "github_actions" for a in apps[::3]},
            protection={},
            branches={},
            snapshots={},
            collecting_since=None,
            teams={f"t{i}": f"Team {i}" for i in range(8)},
        ),
        projects,
    )


class InsightsScaleTest(unittest.TestCase):
    def test_every_section_over_four_thousand_rows_stays_within_the_call_budget(self):
        built, projects = facts()
        audience = audience_of(projects, lambda _: "owner", True)
        management = Management(None)
        sections = {
            "overview": lambda: management.overview(built, audience, 1, 25),
            "delivery": lambda: management.delivery(built, 1, 25),
            "risk": lambda: management.risk(built, audience, 1, 25),
        }

        for name, section in sections.items():
            profile = cProfile.Profile()
            body = profile.runcall(section)
            calls = pstats.Stats(profile).total_calls

            with self.subTest(section=name):
                self.assertTrue(body)
                self.assertLess(calls, CALLS)


if __name__ == "__main__":
    unittest.main()
