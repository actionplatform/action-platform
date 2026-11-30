import json
from datetime import datetime
from types import SimpleNamespace

from action_platform.testing.fixtures import TempCase
from app.core.db import Database
from app.core.db.models import App, Job, Organization, Project, Team
from app.repositories.projects import ProjectsRepository
from app.services.access.caller import Caller
from app.services.jobs import JobQueue
from app.services.projects.view import ProjectView
from tests.support import counted_queries, migrated_url

EARLY = datetime(2026, 1, 1)
LATER = datetime(2026, 2, 1)
LATEST = datetime(2026, 3, 1)
QUERY_BOUND = 5


def caller(*orgs, project_id=None, app_id=None, role="owner", memberships=()):
    return Caller(
        user=SimpleNamespace(id="u1"),
        organizations=[(o, role) for o in orgs],
        organization=None,
        all_organizations=True,
        scope=None,
        token_id=None,
        project_id=project_id,
        app_id=app_id,
        session_token=None,
        memberships=list(memberships),
    )


def project(id: str, organization_id: str, name: str, **fields) -> Project:
    return Project(
        id=id,
        organization_id=organization_id,
        name=name,
        slug=name.lower(),
        description=fields.pop("description", ""),
        created_at=fields.pop("created_at", EARLY),
        **fields,
    )


class ProjectViewTest(TempCase):
    def setUp(self):
        super().setUp()
        self.database = Database(migrated_url(self.tmp_path / "view.db"))

        with self.database.session() as s:
            s.add_all(
                [
                    Organization(id="o1", name="Acme", slug="acme"),
                    Organization(id="o2", name="Beta", slug="beta"),
                ]
            )
            s.flush()
            s.add(Team(id="t1", organization_id="o1", name="Core", slug="core"))
            s.flush()
            s.add_all(
                [
                    project("p1", "o1", "One", team_id="t1"),
                    project("p2", "o1", "Two", description="d", created_at=LATER),
                    project("p3", "o2", "Three"),
                ]
            )
            s.flush()
            s.add(
                App(
                    id="a1",
                    project_id="p1",
                    registry_id="r1",
                    name="api",
                    created_at=LATER,
                    last_synced_at=LATEST,
                )
            )
            s.add(
                Job(
                    id="j1",
                    kind="destroy_project",
                    status="queued",
                    organization_id="o1",
                    payload=json.dumps({"project_id": "p2"}),
                )
            )

        self.session = self.database.sessions()
        self.addCleanup(self.session.close)
        self.view = ProjectView(
            ProjectsRepository(self.session), JobQueue(self.database)
        )
        self.o1 = self.session.get(Organization, "o1")
        self.o2 = self.session.get(Organization, "o2")

    def test_an_app_with_a_live_destroy_job_is_flagged(self):
        with self.database.session() as s:
            s.add(
                Job(
                    id="j2",
                    kind="destroy",
                    status="running",
                    organization_id="o1",
                    app_id="a1",
                    payload="{}",
                )
            )

        first, second = self.view.rows(caller(self.o1), self.o1).items

        self.assertTrue(first.apps[0].tearing_down)
        self.assertTrue(all(not a.tearing_down for a in second.apps))

    def test_rows_join_team_and_apps(self):
        first, second = self.view.rows(caller(self.o1), self.o1).items

        self.assertEqual(first.team.name, "Core")
        self.assertEqual([a.id for a in first.apps], ["a1"])
        self.assertEqual(first.apps[0].registry_id, "r1")
        self.assertIsNone(first.organization)
        self.assertIsNone(second.team)
        self.assertEqual(second.apps, [])

    def test_updated_at_is_the_latest_moment(self):
        first, second = self.view.rows(caller(self.o1), self.o1).items

        self.assertEqual(first.updated_at, LATEST)
        self.assertEqual(second.updated_at, LATER)

    def test_tearing_down_follows_the_queue(self):
        first, second = self.view.rows(caller(self.o1), self.o1).items

        self.assertFalse(first.tearing_down)
        self.assertTrue(second.tearing_down)

    def test_rows_honour_the_token_scope(self):
        rows = self.view.rows(
            caller(self.o1, project_id="p1", app_id="a9"), self.o1
        ).items

        self.assertEqual([r.id for r in rows], ["p1"])
        self.assertEqual(rows[0].apps, [])

    def test_across_tags_every_organization(self):
        rows = self.view.across(caller(self.o1, self.o2)).items

        self.assertEqual([r.id for r in rows], ["p1", "p2", "p3"])
        self.assertEqual([r.organization.name for r in rows], ["Acme", "Acme", "Beta"])

    def test_a_member_gets_the_projects_of_their_teams_with_their_role(self):
        rows = self.view.rows(
            caller(self.o1, role="member", memberships=[("o1", "t1", "viewer")]),
            self.o1,
        ).items

        self.assertEqual([(r.id, r.role) for r in rows], [("p1", "viewer")])
        self.assertFalse(any(rows[0].permissions.values()))

    def test_a_member_of_no_team_sees_no_project(self):
        rows = self.view.rows(caller(self.o1, role="member"), self.o1).items

        self.assertEqual(rows, [])

    def test_a_page_is_sliced_and_counted_by_the_database(self):
        found = self.view.across(caller(self.o1, self.o2), page=2, per=2)

        self.assertEqual([r.id for r in found.items], ["p3"])
        self.assertEqual(found.total, 3)

    def test_the_listing_runs_a_fixed_number_of_queries(self):
        with self.database.session() as s:
            s.add_all(
                project(f"x{i}", "o1", f"Extra {i:02}", team_id="t1") for i in range(20)
            )

        with counted_queries(self.database.engine) as statements:
            rows = self.view.across(caller(self.o1, self.o2)).items

        self.assertEqual(len(rows), 23)
        self.assertLessEqual(len(statements), QUERY_BOUND)
