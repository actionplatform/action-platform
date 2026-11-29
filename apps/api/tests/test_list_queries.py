import json
from datetime import timedelta

from tests.support import counted_queries
from tests.test_access import GateCase

QUERY_BOUND = 15
PROJECTS = 12
TEAMS = 6
DEPLOYMENTS = 30


class ListQueriesTest(GateCase):
    def setUp(self):
        super().setUp()
        self.registry_id = self.register()
        self.seed()

    def seed(self) -> None:
        from app.core.db.models import (
            App,
            Deployment,
            DeploymentStep,
            Job,
            Project,
            Team,
            TeamMember,
            User,
        )
        from app.core.db.models.base import now

        org = self.org["id"]
        at = now()

        with self.app.state.db.session() as s:
            for t in range(TEAMS):
                s.add(Team(id=f"t{t}", organization_id=org, name=f"T{t}", slug=f"t{t}"))
                s.add(User(id=f"u{t}", name=f"U{t}", email=f"u{t}@x.io"))
                s.flush()
                s.add(
                    TeamMember(
                        id=f"tm{t}", team_id=f"t{t}", user_id=f"u{t}", role="developer"
                    )
                )

            for p in range(PROJECTS):
                s.add(
                    Project(
                        id=f"px{p}",
                        organization_id=org,
                        name=f"P{p:02}",
                        slug=f"px{p}",
                        team_id=f"t{p % TEAMS}",
                    )
                )
                s.flush()

                for a in range(2):
                    s.add(
                        App(
                            id=f"px{p}a{a}",
                            project_id=f"px{p}",
                            registry_id=f"reg-px{p}-{a}",
                            name=f"app{a}",
                        )
                    )

            for i in range(DEPLOYMENTS):
                s.add(
                    Deployment(
                        id=f"d{i}",
                        app_id="a1",
                        target="web",
                        kind="lambda",
                        stage="production",
                        version=f"1.{i}.0",
                        status="success",
                        executor="platform",
                        external_ref=f"d{i}",
                        started_at=at - timedelta(hours=i),
                        strategy="canary",
                    )
                )
                s.flush()
                s.add(
                    DeploymentStep(
                        id=f"s{i}",
                        deployment_id=f"d{i}",
                        position=0,
                        kind="shift",
                        params=json.dumps({"percent": 10}),
                        status="succeeded",
                    )
                )
                s.add(
                    Job(
                        id=f"j{i}",
                        kind="deploy",
                        status="done",
                        organization_id=org,
                        app_id="a1",
                        payload=json.dumps({"user_id": f"u{i % TEAMS}"}),
                    )
                )

    def queries(self, url: str) -> list[str]:
        with counted_queries(self.app.state.db.engine) as statements:
            res = self.client.get(url, headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)

        return statements

    def test_projects_list_in_a_fixed_number_of_queries(self):
        self.assertLessEqual(len(self.queries("/api/v1/projects")), QUERY_BOUND)
        self.assertLessEqual(
            len(self.queries("/api/v1/projects?page=1&per=5")), QUERY_BOUND
        )

    def test_teams_list_in_a_fixed_number_of_queries(self):
        self.assertLessEqual(len(self.queries("/api/v1/teams")), QUERY_BOUND)
        self.assertLessEqual(
            len(self.queries("/api/v1/teams?page=2&per=2")), QUERY_BOUND
        )

    def test_deployments_list_in_a_fixed_number_of_queries(self):
        base = "/api/v1/projects/p1/apps/a1/deployments"

        statements = self.queries(base)

        self.assertLessEqual(len(statements), QUERY_BOUND)
        self.assertEqual(sum("FROM deployment_step" in s for s in statements), 1)

        paged = self.queries(f"{base}?page=2&per=10")

        self.assertLessEqual(len(paged), QUERY_BOUND)
        self.assertTrue(any("LIMIT" in s and "OFFSET" in s for s in paged))

    def test_a_deployment_page_keeps_the_version_it_replaced(self):
        body = self.client.get(
            "/api/v1/projects/p1/apps/a1/deployments?page=1&per=2", headers=self.h()
        ).json()

        self.assertEqual(body["total"], DEPLOYMENTS)
        self.assertEqual(
            [d["traffic"]["current_release"] for d in body["deployments"]],
            ["1.1.0", "1.2.0"],
        )

    def test_jobs_read_their_users_in_one_query(self):
        statements = self.queries(f"/api/v1/jobs?app={self.registry_id}&per=20")

        self.assertLessEqual(len(statements), QUERY_BOUND)
        self.assertLessEqual(
            sum("FROM user WHERE user.id IN" in s for s in statements), 1
        )
