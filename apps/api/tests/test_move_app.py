"""Moving an app between projects of one organization keeps everything the platform holds about it."""

from __future__ import annotations

import json
import unittest

from app.services.jobs.kinds import Kind
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class MoveAppTest(GateCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import Project

        self.registry_id = self.register()

        with self.app.state.db.session() as s:
            s.add(
                Project(id="p2", organization_id=self.org["id"], name="Ops", slug="ops")
            )

    def move(self, project="p2", app="a1", token=None, **extra):
        return self.client.post(
            f"/api/v1/apps/{app}/move",
            json={"project": project, **extra},
            headers=self.h(token),
        )

    def project_of(self, app_id="a1") -> str:
        from app.core.db.models import App

        with self.app.state.db.session() as s:
            return s.get(App, app_id).project_id

    def seed(self):
        from app.core.db.models import (
            App,
            AppAdoption,
            AppProtection,
            Deployment,
            ReleaseReadiness,
            SecurityScan,
            VulnerabilityFinding,
        )
        from app.core.shared.clock import now
        from app.repositories.releases import ReleaseStore
        from app.services.jobs import JobQueue

        self.scopes("dev", "prod")
        moment = now()

        with self.app.state.db.session() as s:
            release = ReleaseStore(s).ensure("a1", "v1.0.0", "git", published_at=moment)
            s.add(
                ReleaseReadiness(
                    id="r1", release_id=release.id, stage="prod", status="passed"
                )
            )
            s.add(
                Deployment(
                    id="d1",
                    app_id="a1",
                    target="lambda",
                    kind="aws/lambda",
                    stage="prod",
                    version="1.0.0",
                    release_id=release.id,
                    status="success",
                    executor="platform",
                    external_ref="job-1",
                    started_at=moment,
                )
            )
            s.add(SecurityScan(app_id="a1", scanned_at=moment))
            s.add(
                VulnerabilityFinding(
                    id="v1",
                    app_id="a1",
                    ref_kind="branch",
                    ref_name="main",
                    ref="main",
                    ecosystem="PyPI",
                    package="x",
                    package_version="1",
                    vuln_id="GHSA-1",
                    osv_id="GHSA-1",
                    severity="high",
                    first_seen_at=moment,
                    last_seen_at=moment,
                )
            )
            s.add(AppProtection(app_id="a1", state="{}"))
            s.add(AppAdoption(app_id="a1", state="installed"))
            app = s.get(App, "a1")
            app.ci_host_id = "ci1"
            app.ci_job = "build"
            app.source_host_id = "host1"

        JobQueue(self.app.state.db).enqueue(
            Kind.SYNC,
            {"user_id": self.user_id},
            organization_id=self.org["id"],
            app_id="a1",
        )

    def footprint(self) -> dict:
        from app.core.db.models import App
        from app.repositories.projects import AppFootprint

        with self.app.state.db.session() as s:
            app = s.get(App, "a1")

            return {
                **AppFootprint(s).of(app),
                "registry_id": app.registry_id,
                "releases": len(
                    self.client.get(
                        f"/api/v1/projects/{app.project_id}/apps/a1/releases",
                        headers=self.h(),
                    ).json()["items"]
                ),
            }

    def test_a_move_changes_only_the_project(self):
        self.seed()
        before = self.footprint()

        res = self.move()

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertFalse(body["dry_run"])
        self.assertEqual(body["project"]["id"], "p2")
        self.assertEqual(
            [
                (a["id"], a["from_project"]["id"], a["to_project"]["id"], a["moved"])
                for a in body["apps"]
            ],
            [("a1", "p1", "p2", True)],
        )
        self.assertEqual(self.project_of(), "p2")
        after = self.footprint()
        self.assertEqual(after, {**before, "jobs": before["jobs"] + 1})
        self.assertEqual(before["scopes"], 2)
        self.assertEqual(before["deployments"], 1)
        self.assertEqual(before["readiness"], 1)
        self.assertEqual(before["releases"], 1)
        self.assertTrue(
            before["ci_link"] and before["code_host"] and before["protection"]
        )
        self.assertEqual(
            self.client.get(
                "/api/v1/projects/p1/apps/a1/scopes", headers=self.h()
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                "/api/v1/projects/p2/apps/a1/scopes", headers=self.h()
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/apps/{self.registry_id}", headers=self.h()
            ).status_code,
            200,
        )

    def test_the_registry_id_and_the_slug_name_the_ends(self):
        res = self.move(project="ops", app=self.registry_id)

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(self.project_of(), "p2")

    def test_a_dry_run_moves_nothing(self):
        res = self.move(dry_run=True)

        self.assertEqual(res.status_code, 200, res.text)
        self.assertTrue(res.json()["dry_run"])
        self.assertTrue(res.json()["apps"][0]["moved"])
        self.assertEqual(self.project_of(), "p1")

    def test_moving_into_its_own_project_is_a_no_op(self):
        res = self.move(project="p1")

        self.assertEqual(res.status_code, 200, res.text)
        self.assertFalse(res.json()["apps"][0]["moved"])

    def test_the_move_is_audited_and_shown_in_the_activity(self):
        from app.core.db.models import Job

        self.assertEqual(self.move().status_code, 200)

        with self.app.state.db.session() as s:
            job = s.query(Job).filter_by(kind=Kind.MOVE, app_id="a1").one()
            payload = json.loads(job.payload)

        self.assertEqual(payload["user_id"], self.user_id)
        self.assertEqual(payload["body"]["actor"], "Ana")
        self.assertEqual(payload["body"]["from_project"], {"id": "p1", "name": "Web"})
        self.assertEqual(payload["body"]["to_project"], {"id": "p2", "name": "Ops"})
        events = self.client.get(
            "/api/v1/projects/p2/apps/a1/activity?kind=move", headers=self.h()
        ).json()["events"]
        self.assertEqual(
            [(e["kind"], e["title"], e["detail"]) for e in events],
            [("move", "Moved from Web to Ops", "Ana")],
        )

    def test_bulk_moves_every_app_or_none(self):
        from app.core.db.models import App

        with self.app.state.db.session() as s:
            s.add(App(id="a2", project_id="p1", registry_id="other-reg", name="other"))

        res = self.client.post(
            "/api/v1/apps/move",
            json={"apps": ["a1", "a2"], "project": "ops"},
            headers=self.h(),
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual([a["id"] for a in res.json()["apps"]], ["a1", "a2"])
        self.assertEqual((self.project_of("a1"), self.project_of("a2")), ("p2", "p2"))

        refused = self.client.post(
            "/api/v1/apps/move",
            json={"apps": ["a1", "nope"], "project": "p1"},
            headers=self.h(),
        )
        self.assertEqual(refused.status_code, 404)
        self.assertEqual(self.project_of("a1"), "p2")

    def test_another_organization_is_refused(self):
        from app.core.db.models import Project

        other = self.client.post(
            "/api/auth/organizations",
            json={"name": "Beta", "slug": "beta"},
            headers=self.h(),
        ).json()

        with self.app.state.db.session() as s:
            s.add(Project(id="p9", organization_id=other["id"], name="Far", slug="far"))

        every = self.token("read write release admin org:*")
        res = self.move(project="far", token=every)

        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn("another organization", res.json()["detail"])
        self.assertEqual(self.project_of(), "p1")

    def test_an_unknown_project_or_app_is_404(self):
        self.assertEqual(self.move(project="nope").status_code, 404)
        self.assertEqual(self.move(app="nope").status_code, 404)

    def test_owner_and_admin_move_anywhere(self):
        from app.core.db.models import Member

        for role in ("owner", "admin"):
            with self.subTest(role=role):
                with self.app.state.db.session() as s:
                    s.query(Member).update({"role": role})

                target = "p2" if self.project_of() == "p1" else "p1"
                self.assertEqual(self.move(project=target).status_code, 200)
                self.assertEqual(self.project_of(), target)

    def test_a_maintainer_of_both_projects_moves(self):
        self.team_role("maintainer", "p1")
        self.team_role("maintainer", "p2")

        self.assertEqual(self.move().status_code, 200)
        self.assertEqual(self.project_of(), "p2")

    def test_a_maintainer_of_one_project_is_refused(self):
        from app.core.db.models import Project

        self.team_role("maintainer", "p1")
        self.team_role("deployer", "p2")

        res = self.move()
        self.assertEqual(res.status_code, 403, res.text)
        self.assertIn("project.manage", res.json()["detail"])

        with self.app.state.db.session() as s:
            s.get(Project, "p2").team_id = None

        self.assertEqual(self.move().status_code, 404)
        self.assertEqual(self.project_of(), "p1")

    def test_a_maintainer_of_neither_project_is_refused(self):
        self.team_role("deployer", "p1")
        self.team_role("maintainer", "p2")

        self.assertEqual(self.move().status_code, 403)
        self.assertEqual(self.project_of(), "p1")

    def test_no_team_role_hides_the_app(self):
        from app.core.db.models import Member

        with self.app.state.db.session() as s:
            s.query(Member).update({"role": "member"})

        self.assertEqual(self.move().status_code, 404)

    def test_a_deployer_is_refused(self):
        self.team_role("deployer", "p1")
        self.team_role("deployer", "p2")

        res = self.move()

        self.assertEqual(res.status_code, 403)
        self.assertEqual(self.project_of(), "p1")

    def test_the_token_needs_the_admin_scope(self):
        res = self.move(token=self.token("read write release"))

        self.assertEqual(res.status_code, 403)

    def test_a_caller_who_loses_sight_of_the_app_gets_404(self):
        from app.core.db.models import Project

        self.team_role("maintainer", "p1")
        self.team_role("maintainer", "p2")

        self.assertEqual(self.move().status_code, 200)

        with self.app.state.db.session() as s:
            s.get(Project, "p2").team_id = "t-deployer-none"

        self.assertEqual(
            self.client.get(
                "/api/v1/projects/p2/apps/a1", headers=self.h()
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/apps/{self.registry_id}", headers=self.h()
            ).status_code,
            404,
        )


@unittest.skipUnless(TestClient, "fastapi is not installed")
class RemovalPreviewTest(GateCase):
    def test_it_lists_what_removing_loses(self):
        self.register()
        self.scopes("dev")

        res = self.client.get("/api/v1/projects/p1/apps/a1/removal", headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(body["scopes"], 1)
        self.assertIn("1 scopes", body["lost"])
        self.assertTrue(body["manifest"])
        self.assertEqual(body["warnings"], [])

    def test_a_repository_without_platform_toml_warns(self):
        from action_platform.testing.fixtures import git

        self.register()
        git(self.repo, "rm", "-q", "platform.toml")
        git(self.repo, "commit", "-q", "-m", "chore: drop platform.toml")

        body = self.client.get(
            "/api/v1/projects/p1/apps/a1/removal", headers=self.h()
        ).json()

        self.assertFalse(body["manifest"])
        self.assertEqual(
            body["warnings"],
            [
                "this app can't be registered again without installing the platform on the repository"
            ],
        )

    def test_it_needs_project_manage(self):
        self.register()
        self.team_role("deployer")

        self.assertEqual(
            self.client.get(
                "/api/v1/projects/p1/apps/a1/removal", headers=self.h()
            ).status_code,
            403,
        )
