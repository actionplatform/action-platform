from __future__ import annotations

import json
from datetime import datetime, timedelta
from types import SimpleNamespace

from alembic import command
from sqlalchemy import text

from action_platform.core.access import PROJECT_PERMISSIONS
from action_platform.testing.fixtures import TempCase
from app.services.access.caller import Caller

BEFORE = {
    "owner": set(PROJECT_PERMISSIONS),
    "admin": set(PROJECT_PERMISSIONS),
    "deployer": {"app.release", "app.configure", "app.flow", "app.sync"},
    "developer": {"app.configure", "app.flow", "app.sync"},
    "member": {"app.configure", "app.flow", "app.sync"},
    "viewer": set(),
}
NOW = datetime(2026, 11, 1)


class TeamRolesMigrationTest(TempCase):
    def setUp(self):
        super().setUp()
        from app.core.db import Database

        self.db = Database(f"sqlite:///{self.tmp_path / 'm.db'}")
        self.config = self.db.config()
        command.upgrade(self.config, "0048")

    def tearDown(self):
        self.db.dispose()
        super().tearDown()

    def run_sql(self, sql: str, **params) -> list:
        with self.db.engine.begin() as c:
            result = c.execute(text(sql), params)

            return result.all() if result.returns_rows else []

    def seed(self) -> None:
        people = {
            "own": "owner",
            "adm": "admin",
            "dep": "deployer",
            "dev": "developer",
            "old": "member",
            "vie": "viewer",
            "odd": "king",
            "lone": "developer",
        }

        for user in [*people, "inv"]:
            self.run_sql(
                "INSERT INTO user (id, name, email, email_verified, created_at, updated_at) VALUES (:id, :id, :email, 0, :t, :t)",
                id=user,
                email=f"{user}@x.io",
                t=NOW,
            )

        for org in ("o1", "o2"):
            self.run_sql(
                "INSERT INTO organization (id, name, slug, created_at) VALUES (:id, :id, :id, :t)",
                id=org,
                t=NOW,
            )

        for user, role in people.items():
            self.run_sql(
                "INSERT INTO member (id, organization_id, user_id, role, created_at) VALUES (:id, 'o1', :u, :r, :t)",
                id=f"m-{user}",
                u=user,
                r=role,
                t=NOW,
            )

        self.run_sql(
            "INSERT INTO member (id, organization_id, user_id, role, created_at) VALUES ('m2', 'o2', 'dev', 'viewer', :t)",
            t=NOW,
        )

        for team in ("t1", "t2"):
            self.run_sql(
                "INSERT INTO team (id, organization_id, name, slug, created_at) VALUES (:id, 'o1', :id, :id, :t)",
                id=team,
                t=NOW,
            )

        for row, (team, user) in enumerate(
            [("t1", "dep"), ("t1", "adm"), ("t2", "dev"), ("t2", "vie")]
        ):
            self.run_sql(
                "INSERT INTO team_member (id, team_id, user_id, created_at) VALUES (:id, :team, :user, :t)",
                id=f"tm{row}",
                team=team,
                user=user,
                t=NOW,
            )

        for project, org, team in [
            ("p1", "o1", "t1"),
            ("p2", "o1", "t2"),
            ("p3", "o1", None),
            ("p4", "o2", None),
        ]:
            self.run_sql(
                "INSERT INTO project (id, organization_id, name, slug, team_id, created_at) VALUES (:id, :org, :id, :id, :team, :t)",
                id=project,
                org=org,
                team=team,
                t=NOW,
            )

        for invitation, role, teams in [
            ("i1", "deployer", ["t1"]),
            ("i2", "viewer", None),
            ("i3", "admin", None),
        ]:
            self.run_sql(
                "INSERT INTO invitation (id, organization_id, email, team_ids, role, status, expires_at, created_at, inviter_id) VALUES (:id, 'o1', :email, :teams, :role, 'pending', :exp, :t, 'own')",
                id=invitation,
                email=f"{invitation}@x.io",
                teams=json.dumps(teams) if teams else None,
                role=role,
                exp=NOW + timedelta(days=700),
                t=NOW,
            )

    def access_after(self) -> dict[tuple[str, str], set[str] | None]:
        orgs = {
            o: SimpleNamespace(id=o)
            for (o,) in self.run_sql("SELECT id FROM organization")
        }
        projects = [
            SimpleNamespace(id=p, organization_id=o, team_id=t)
            for p, o, t in self.run_sql(
                "SELECT id, organization_id, team_id FROM project"
            )
        ]
        found = {}

        for (user,) in self.run_sql("SELECT DISTINCT user_id FROM member"):
            caller = Caller(
                user=SimpleNamespace(id=user),
                organizations=[
                    (orgs[o], r)
                    for o, r in self.run_sql(
                        "SELECT organization_id, role FROM member WHERE user_id = :u",
                        u=user,
                    )
                ],
                organization=None,
                all_organizations=True,
                scope=None,
                token_id=None,
                project_id=None,
                app_id=None,
                session_token=None,
                memberships=list(
                    self.run_sql(
                        "SELECT team.organization_id, team_member.team_id, team_member.role FROM team_member JOIN team ON team.id = team_member.team_id WHERE team_member.user_id = :u",
                        u=user,
                    )
                ),
            )

            for project in projects:
                permissions = caller.project_permissions(project)
                found[(user, project.id)] = (
                    None
                    if permissions is None
                    else {p for p, ok in permissions.items() if ok}
                )

        return found

    def access_before(self) -> dict[tuple[str, str], set[str] | None]:
        roles = {
            (u, o): r
            for u, o, r in self.run_sql(
                "SELECT user_id, organization_id, role FROM member"
            )
        }
        projects = self.run_sql("SELECT id, organization_id FROM project")

        return {
            (user, project): set(BEFORE.get(roles[(user, org)], set()))
            if (user, org) in roles
            else None
            for user in {u for u, _ in roles}
            for project, org in projects
        }

    def test_nobody_loses_or_gains_access(self):
        self.seed()
        before = self.access_before()

        command.upgrade(self.config, "0049")

        after = self.access_after()
        self.assertEqual(after, before)

    def test_roles_teams_and_general(self):
        self.seed()

        command.upgrade(self.config, "0049")

        self.assertEqual(
            dict(
                self.run_sql(
                    "SELECT user_id, role FROM member WHERE organization_id = 'o1'"
                )
            ),
            {
                "own": "owner",
                "adm": "admin",
                "dep": "member",
                "dev": "member",
                "old": "member",
                "vie": "member",
                "odd": "member",
                "lone": "member",
            },
        )
        general = self.run_sql(
            "SELECT id FROM team WHERE organization_id = 'o1' AND slug = 'general'"
        )
        self.assertEqual(len(general), 1)
        general_id = general[0][0]
        self.assertEqual(
            dict(self.run_sql("SELECT id, team_id FROM project")),
            {"p1": "t1", "p2": "t2", "p3": general_id, "p4": self.general_of("o2")},
        )
        self.assertEqual(
            dict(
                self.run_sql(
                    "SELECT user_id, role FROM team_member WHERE team_id = 't1'"
                )
            ),
            {
                "dep": "deployer",
                "adm": "maintainer",
                "dev": "developer",
                "old": "developer",
                "vie": "viewer",
                "odd": "viewer",
                "lone": "developer",
            },
        )
        invitations = {
            i: (r, json.loads(t) if t else None)
            for i, r, t in self.run_sql("SELECT id, role, teams FROM invitation")
        }
        self.assertEqual(invitations["i1"][0], "member")
        self.assertEqual(
            invitations["i1"][1],
            {"t1": "deployer", "t2": "deployer", general_id: "deployer"},
        )
        self.assertEqual(set(invitations["i2"][1].values()), {"viewer"})
        self.assertEqual(invitations["i3"], ("admin", None))

    def general_of(self, org: str) -> str:
        return self.run_sql(
            "SELECT id FROM team WHERE organization_id = :o AND slug = 'general'", o=org
        )[0][0]

    def test_a_second_run_changes_nothing(self):
        self.seed()
        command.upgrade(self.config, "0049")
        first = self.access_after()
        command.downgrade(self.config, "0048")
        command.upgrade(self.config, "0049")

        self.assertEqual(self.access_after(), first)

    def test_downgrade_restores_the_organization_role_from_the_highest_team_role(self):
        self.seed()
        command.upgrade(self.config, "0049")
        self.run_sql(
            "UPDATE team_member SET role = 'viewer' WHERE user_id = 'dep' AND team_id != 't1'"
        )

        command.downgrade(self.config, "0048")

        self.assertEqual(
            dict(
                self.run_sql(
                    "SELECT user_id, role FROM member WHERE organization_id = 'o1'"
                )
            ),
            {
                "own": "owner",
                "adm": "admin",
                "dep": "deployer",
                "dev": "developer",
                "old": "developer",
                "vie": "viewer",
                "odd": "viewer",
                "lone": "developer",
            },
        )
        self.assertEqual(
            dict(self.run_sql("SELECT id, role FROM invitation")),
            {"i1": "deployer", "i2": "viewer", "i3": "admin"},
        )
