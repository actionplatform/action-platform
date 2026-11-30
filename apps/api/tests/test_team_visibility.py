from __future__ import annotations

from app.services.jobs.kinds import Kind
from tests.roles import ROLES, RoleCase
from tests.test_access import GateCase

HIDDEN = [
    ("GET", "/api/v1/projects/p1/apps"),
    ("GET", "/api/v1/projects/p1/apps/a1"),
    ("GET", "/api/v1/projects/p1/apps/a1/releases"),
    ("GET", "/api/v1/projects/p1/apps/a1/pull-requests"),
    ("GET", "/api/v1/projects/p1/apps/a1/deployments"),
    ("GET", "/api/v1/projects/p1/apps/a1/deploy-targets"),
    ("GET", "/api/v1/projects/p1/apps/a1/scopes"),
    ("GET", "/api/v1/projects/p1/apps/a1/ci"),
    ("GET", "/api/v1/projects/p1/apps/a1/ci/runs"),
    ("GET", "/api/v1/projects/p1/apps/a1/protection"),
    ("GET", "/api/v1/projects/p1/apps/a1/activity"),
    ("GET", "/api/v1/projects/p1/apps/a1/context-prompt"),
    ("GET", "/api/v1/projects/p1/apps/a1/ai/jobs/nope"),
    ("GET", "/api/v1/projects/p1/apps/a1/ai-fix/nope"),
    ("POST", "/api/v1/projects/p1/apps/a1/ai-fix/nope/cancel"),
    ("POST", "/api/v1/projects/p1/apps/a1/imports"),
    ("POST", "/api/v1/projects/p1/apps/a1/ci/sync"),
    ("POST", "/api/v1/projects/p1/apps/a1/deployments/sync"),
    ("GET", "/api/v1/projects/p1/security"),
    ("POST", "/api/v1/projects/p1/security/scan"),
    ("GET", "/api/v1/projects/p1/adoption"),
    ("GET", "/api/v1/projects/p1/install/plan"),
    ("GET", "/api/v1/projects/p1/context/prompt"),
    ("PUT", "/api/v1/projects/p1/team"),
    ("DELETE", "/api/v1/projects/p1"),
    ("DELETE", "/api/v1/projects/p1/apps/a1"),
]


class TeamVisibilityTest(GateCase):
    def setUp(self):
        super().setUp()
        self.registry_id = self.register()

    def hide(self) -> None:
        from app.core.db.models import Member, Project, Team, TeamMember

        with self.app.state.db.session() as s:
            s.query(Member).update({"role": "member"})
            s.add(
                Team(
                    id="mine", organization_id=self.org["id"], name="Mine", slug="mine"
                )
            )
            s.add(
                Team(id="other", organization_id=self.org["id"], name="Other", slug="o")
            )
            s.flush()
            s.add(
                TeamMember(
                    id="tm", team_id="mine", user_id=self.user_id, role="maintainer"
                )
            )
            s.get(Project, "p1").team_id = "other"

    def call(self, method: str, path: str, token: str | None = None):
        return self.client.request(
            method, path, json={} if method != "GET" else None, headers=self.h(token)
        )

    def test_an_owner_sees_the_project(self):
        self.assertEqual(self.call("GET", "/api/v1/projects/p1/apps").status_code, 200)
        self.assertEqual(
            [p["id"] for p in self.call("GET", "/api/v1/projects").json()], ["p1"]
        )

    def test_every_project_and_app_surface_answers_404_outside_the_team(self):
        self.hide()

        for method, path in HIDDEN:
            with self.subTest(method=method, path=path):
                self.assertEqual(self.call(method, path).status_code, 404)

    def test_the_workspace_routes_answer_404(self):
        self.hide()

        for method, path in [
            ("GET", f"/api/v1/apps/{self.registry_id}"),
            ("GET", f"/api/v1/apps/{self.registry_id}/branches"),
            ("POST", f"/api/v1/apps/{self.registry_id}/sync"),
            ("POST", f"/api/v1/apps/{self.registry_id}/release"),
        ]:
            with self.subTest(method=method, path=path):
                self.assertEqual(self.call(method, path).status_code, 404)

    def test_listings_and_counts_leave_the_project_out(self):
        self.hide()

        self.assertEqual(self.call("GET", "/api/v1/projects").json(), [])
        self.assertEqual(self.call("GET", "/api/v1/apps").json(), [])
        self.assertEqual(self.call("GET", "/api/v1/projects/-/apps").json(), [])
        self.assertEqual(
            self.call("GET", "/api/v1/dashboard?fresh=true").json()["apps"], 0
        )

        every = self.token("read write org:*")

        self.assertEqual(self.call("GET", "/api/v1/projects", every).json(), [])
        self.assertEqual(self.call("GET", "/api/v1/apps", every).json(), [])

    def test_jobs_and_their_logs_answer_404(self):
        from app.services.jobs import JobQueue

        job = JobQueue(self.app.state.db).enqueue(
            Kind.SYNC,
            {"user_id": "someone"},
            organization_id=self.org["id"],
            app_id="a1",
        )
        self.assertEqual(self.call("GET", f"/api/v1/jobs/{job.id}").status_code, 200)
        self.hide()

        for path in (
            f"/api/v1/jobs/{job.id}",
            f"/api/v1/jobs/{job.id}/logs",
            f"/api/v1/jobs?app={self.registry_id}",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.call("GET", path).status_code, 404)

    def test_a_project_without_a_team_is_for_owners_and_admins(self):
        from app.core.db.models import Member

        self.assertEqual(self.call("GET", "/api/v1/projects/p1/apps").status_code, 200)

        with self.app.state.db.session() as s:
            s.query(Member).update({"role": "member"})

        self.assertEqual(self.call("GET", "/api/v1/projects/p1/apps").status_code, 404)
        self.assertEqual(self.call("GET", "/api/v1/projects").json(), [])

    def test_the_owning_team_role_decides(self):
        self.team_role("viewer")

        rows = self.call("GET", "/api/v1/projects").json()
        self.assertEqual([(r["id"], r["role"]) for r in rows], [("p1", "viewer")])
        self.assertFalse(any(rows[0]["permissions"].values()))
        self.assertEqual(self.call("GET", "/api/v1/projects/p1/apps").status_code, 200)
        refused = self.call("POST", f"/api/v1/apps/{self.registry_id}/sync")
        self.assertEqual(refused.status_code, 403)
        self.assertEqual(
            self.call("POST", "/api/v1/projects/p1/apps/a1/imports").status_code, 403
        )
        self.assertEqual(self.call("DELETE", "/api/v1/projects/p1").status_code, 403)

    def test_the_token_scope_narrows_on_top(self):
        self.team_role("maintainer")
        read = self.token("read")

        rows = self.call("GET", "/api/v1/projects", read).json()
        self.assertFalse(any(rows[0]["permissions"].values()))
        self.assertEqual(
            self.call("POST", "/api/v1/projects/p1/apps/a1/imports", read).status_code,
            403,
        )

    def test_organization_management_stays_with_owners_and_admins(self):
        self.team_role("maintainer")

        self.assertEqual(self.call("GET", "/api/v1/invitations").status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/v1/teams", json={"name": "New"}, headers=self.h()
            ).status_code,
            403,
        )


class SystemJobsTest(GateCase):
    def setUp(self):
        super().setUp()
        from app.services.jobs import JobQueue

        self.register()
        self.job = JobQueue(self.app.state.db).enqueue(Kind.RETENTION_SWEEP, {})

    def answers(self, token: str | None = None) -> list[int]:
        return [
            self.client.get(path, headers=self.h(token)).status_code
            for path in (
                f"/api/v1/jobs/{self.job.id}",
                f"/api/v1/jobs/{self.job.id}/logs",
            )
        ]

    def seat(self, role: str) -> None:
        from app.core.db.models import Member, TeamMember

        if role in ("owner", "admin"):
            with self.app.state.db.session() as s:
                s.query(Member).update({"role": role})
                s.query(TeamMember).filter_by(user_id=self.user_id).delete()
        elif role == "member without team":
            with self.app.state.db.session() as s:
                s.query(Member).update({"role": "member"})
                s.query(TeamMember).filter_by(user_id=self.user_id).delete()
        else:
            self.team_role(role)

    def test_only_the_owner_reads_a_job_of_no_organization_and_its_logs(self):
        expected = {
            "owner": [200, 200],
            "admin": [404, 404],
            "maintainer": [404, 404],
            "deployer": [404, 404],
            "developer": [404, 404],
            "viewer": [404, 404],
            "member without team": [404, 404],
        }

        for role, answers in expected.items():
            with self.subTest(role=role):
                self.seat(role)

                self.assertEqual(self.answers(), answers)

    def test_an_owner_token_that_cannot_manage_the_organization_does_not_see_it(self):
        self.assertEqual(self.answers(self.token("read write release")), [404, 404])
        self.assertEqual(
            self.answers(self.token("read write release admin")), [200, 200]
        )

    def test_an_owner_of_another_organization_sees_it_only_acting_there(self):
        from app.core.db.models import Member, Session

        other = self.client.post(
            "/api/auth/organizations",
            json={"name": "Beta", "slug": "beta"},
            headers=self.h(),
        ).json()

        with self.app.state.db.session() as s:
            s.query(Member).filter_by(organization_id=self.org["id"]).update(
                {"role": "member"}
            )

        answers = []

        for org in (self.org["id"], other["id"]):
            with self.app.state.db.session() as s:
                s.query(Session).filter_by(token=self.session).update(
                    {"active_organization_id": org}
                )

            answers.append(self.answers())

        self.assertEqual(answers, [[404, 404], [200, 200]])


class TokenOrganizationTest(RoleCase):
    def setUp(self):
        super().setUp()
        from app.services.jobs import JobQueue

        self.registry_id = self.register()
        self.job = JobQueue(self.app.state.db).enqueue(
            Kind.SYNC,
            {"user_id": "someone"},
            organization_id=self.org["id"],
            app_id="a1",
        )
        self.beta = self.client.post(
            "/api/auth/organizations",
            json={"name": "Beta", "slug": "beta"},
            headers=self.h(),
        ).json()

    def answers(self, token: str | None = None) -> list[int]:
        return [
            self.client.get(path, headers=self.h(token)).status_code
            for path in (
                f"/api/v1/jobs/{self.job.id}",
                f"/api/v1/jobs/{self.job.id}/logs",
                f"/api/v1/jobs?app={self.registry_id}",
            )
        ]

    def test_a_token_of_another_organization_finds_no_job_whatever_the_role(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                beta = self.token(f"read write org:{self.beta['id']}")
                acme = self.token(f"read write org:{self.org['id']}")
                seen = self.expected(role, ROLES[:-1])

                self.assertEqual(self.answers(beta), [404, 404, 404])
                self.assertEqual(self.answers(acme), [seen, seen, seen])

    def test_the_session_and_a_token_of_every_organization_still_read_it(self):
        self.assertEqual(self.answers(), [200, 200, 200])
        self.assertEqual(self.answers(self.token("read org:*")), [200, 200, 200])

    def test_a_job_about_no_project_stays_in_its_organization(self):
        from app.services.jobs import JobQueue

        job = JobQueue(self.app.state.db).enqueue(
            Kind.SYNC, {"user_id": self.user_id}, organization_id=self.org["id"]
        )
        beta = self.token(f"read write org:{self.beta['id']}")
        acme = self.token(f"read write org:{self.org['id']}")

        for token, status in ((beta, 404), (acme, 200)):
            for path in (f"/api/v1/jobs/{job.id}", f"/api/v1/jobs/{job.id}/logs"):
                with self.subTest(path=path, status=status):
                    self.assertEqual(
                        self.client.get(path, headers=self.h(token)).status_code,
                        status,
                    )
