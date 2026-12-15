"""Audit events of an organization: invitations created, accepted and cancelled, imports, members removed and leaving, teams renamed and deleted, team members added, removed and given another role (approved or not), the default branch protection changed — each with who did it, read only by owners and admins."""

from __future__ import annotations

import json
import unittest

from tests.roles import ROLES, RoleCase
from tests.test_approval_team import TEAM, TeamCase
from tests.test_import_github import ImportCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

EVENTS = "/api/v1/audit-events"


def recorded(app, kind: str | None = None) -> list[dict]:
    from app.core.db.models import AuditEvent

    with app.state.db.session() as s:
        query = s.query(AuditEvent).order_by(AuditEvent.at, AuditEvent.id)

        if kind is not None:
            query = query.filter(AuditEvent.kind == kind)

        return [
            {
                "organization_id": e.organization_id,
                "kind": e.kind,
                "actor_id": e.actor_id,
                "actor": e.actor,
                "subject": e.subject,
                "payload": json.loads(e.payload),
            }
            for e in query
        ]


@unittest.skipUnless(TestClient, "fastapi is not installed")
class AuditCase(RoleCase):
    def setUp(self):
        super().setUp()
        self.register()

    def person(self, uid: str, name: str) -> None:
        from app.core.db.models import Member, User

        with self.app.state.db.session() as s:
            s.add(User(id=uid, name=name, email=f"{uid}@example.com"))
            s.flush()
            s.add(
                Member(
                    id=f"m-{uid}",
                    organization_id=self.org["id"],
                    user_id=uid,
                    role="member",
                )
            )

    def team(self, id: str = "t-core", name: str = "Core") -> str:
        from app.core.db.models import Team

        with self.app.state.db.session() as s:
            s.add(Team(id=id, organization_id=self.org["id"], name=name, slug=id))

        return id

    def one(self, kind: str) -> dict:
        found = recorded(self.app, kind)
        self.assertEqual(len(found), 1, found)

        return found[0]


class InvitationEventsTest(AuditCase):
    def setUp(self):
        super().setUp()
        self.team()

    def carol(self) -> str:
        from sqlalchemy import update

        from app.core.db.models import User

        beta = self.client.post(
            "/api/auth/organizations",
            json={"name": "Beta", "slug": "beta"},
            headers=self.h(),
        ).json()
        self.client.post(
            "/api/auth/members",
            json={
                "organization_id": beta["id"],
                "name": "Carol",
                "email": "carol@example.com",
                "password": "password1",
                "role": "owner",
            },
            headers=self.h(),
        )

        with self.app.state.db.session() as s:
            s.execute(
                update(User)
                .where(User.email == "carol@example.com")
                .values(must_change_password=False)
            )

        return self.client.post(
            "/api/auth/sign-in",
            json={"email": "carol@example.com", "password": "password1"},
        ).json()["session"]["token"]

    def invite(self, email: str = "carol@example.com") -> str:
        res = self.client.post(
            "/api/v1/invitations",
            json={
                "email": email,
                "role": "member",
                "teams": [{"team_id": "t-core", "role": "deployer"}],
            },
            headers={**self.h(), "X-Organization": self.org["id"]},
        )
        self.assertEqual(res.status_code, 201, res.text)

        return res.json()["id"]

    def test_an_invitation_records_who_invited_whom_with_which_role_and_teams(self):
        self.invite()
        event = self.one("invitation.created")

        self.assertEqual(event["organization_id"], self.org["id"])
        self.assertEqual(event["actor_id"], self.user_id)
        self.assertEqual(event["actor"], "Ana")
        self.assertEqual(event["subject"], "carol@example.com")
        self.assertEqual(event["payload"]["role"], "member")
        self.assertEqual(
            event["payload"]["teams"],
            [{"id": "t-core", "name": "Core", "role": "deployer"}],
        )

    def test_the_payload_keeps_no_invitation_token(self):
        id = self.invite()
        event = self.one("invitation.created")

        self.assertNotIn(id, json.dumps(event))

    def test_accepting_records_the_person_who_joined(self):
        carol = self.carol()
        id = self.invite()
        res = self.client.post(
            f"/api/auth/invitations/{id}/accept", headers=self.h(carol)
        )
        self.assertEqual(res.status_code, 200, res.text)
        event = self.one("invitation.accepted")

        self.assertEqual(event["actor"], "Carol")
        self.assertEqual(event["subject"], "carol@example.com")
        self.assertEqual(event["payload"]["role"], "member")
        self.assertEqual(event["payload"]["teams"][0]["name"], "Core")

    def test_an_account_added_by_email_that_exists_is_invited_and_recorded(self):
        self.carol()
        res = self.client.post(
            "/api/auth/members",
            json={
                "organization_id": self.org["id"],
                "name": "Carol",
                "email": "carol@example.com",
                "password": "password1",
                "role": "admin",
            },
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 201, res.text)
        event = self.one("invitation.created")

        self.assertEqual(event["actor"], "Ana")
        self.assertEqual(event["payload"]["role"], "admin")

    def test_cancelling_records_who_cancelled_it(self):
        id = self.invite()
        res = self.client.delete(
            f"/api/v1/invitations/{id}",
            headers={**self.h(), "X-Organization": self.org["id"]},
        )
        self.assertEqual(res.status_code, 204, res.text)
        event = self.one("invitation.cancelled")

        self.assertEqual(event["actor"], "Ana")
        self.assertEqual(event["subject"], "carol@example.com")

    def test_a_refused_cancel_records_nothing(self):
        id = self.invite()
        headers = {**self.h(), "X-Organization": self.org["id"]}
        self.client.delete(f"/api/v1/invitations/{id}", headers=headers)
        res = self.client.delete(f"/api/v1/invitations/{id}", headers=headers)

        self.assertEqual(res.status_code, 409)
        self.assertEqual(len(recorded(self.app, "invitation.cancelled")), 1)


class MemberEventsTest(AuditCase):
    def test_removing_a_member_records_who_removed_whom_and_their_role(self):
        self.person("dan", "Dan")
        res = self.client.delete("/api/v1/members/dan", headers=self.h())
        self.assertEqual(res.status_code, 204, res.text)
        event = self.one("member.removed")

        self.assertEqual(event["actor"], "Ana")
        self.assertEqual(event["subject"], "Dan")
        self.assertEqual(event["payload"]["member_id"], "dan")
        self.assertEqual(event["payload"]["email"], "dan@example.com")
        self.assertEqual(event["payload"]["role"], "member")

    def test_leaving_records_the_member_who_left(self):
        self.as_role("developer")
        res = self.client.post("/api/v1/organization/leave", headers=self.h())
        self.assertEqual(res.status_code, 204, res.text)
        event = self.one("member.left")

        self.assertEqual(event["actor_id"], self.user_id)
        self.assertEqual(event["subject"], "Ana")
        self.assertEqual(event["payload"]["role"], "member")

    def test_a_refused_leave_records_nothing(self):
        res = self.client.post("/api/v1/organization/leave", headers=self.h())

        self.assertEqual(res.status_code, 409)
        self.assertEqual(recorded(self.app, "member.left"), [])


class TeamEventsTest(AuditCase):
    def setUp(self):
        super().setUp()
        self.person("dan", "Dan")
        self.team()

    def test_deleting_a_team_records_its_name(self):
        res = self.client.delete("/api/v1/teams/t-core", headers=self.h())
        self.assertEqual(res.status_code, 204, res.text)
        event = self.one("team.deleted")

        self.assertEqual(event["actor"], "Ana")
        self.assertEqual(event["subject"], "Core")
        self.assertEqual(event["payload"]["team"], {"id": "t-core", "name": "Core"})

    def test_renaming_a_team_records_the_names(self):
        res = self.client.put(
            "/api/v1/teams/t-core", json={"name": "Platform"}, headers=self.h()
        )
        self.assertEqual(res.status_code, 200, res.text)
        event = self.one("team.updated")

        self.assertEqual(event["actor"], "Ana")
        self.assertEqual(event["subject"], "Platform")
        self.assertEqual(event["payload"]["before"], "Core")
        self.assertEqual(event["payload"]["after"], "Platform")

    def test_a_team_that_owns_projects_is_not_deleted(self):
        from app.core.db.models import Project

        with self.app.state.db.session() as s:
            s.add(
                Project(
                    id="p-shop",
                    organization_id=self.org["id"],
                    name="Shop",
                    slug="shop",
                    team_id="t-core",
                )
            )

        res = self.client.delete("/api/v1/teams/t-core", headers=self.h())

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("Shop", res.text)
        self.assertEqual(recorded(self.app, "team.deleted"), [])

    def test_adding_changing_and_removing_a_team_member_each_leave_an_event(self):
        members = "/api/v1/teams/t-core/members"
        added = self.client.post(
            members, json={"user_id": "dan", "role": "developer"}, headers=self.h()
        )
        changed = self.client.put(
            f"{members}/dan", json={"role": "maintainer"}, headers=self.h()
        )
        removed = self.client.delete(f"{members}/dan", headers=self.h())

        self.assertEqual(
            [added.status_code, changed.status_code, removed.status_code],
            [201, 200, 204],
        )
        self.assertEqual(
            [
                (
                    e["kind"],
                    e["subject"],
                    e["payload"].get("before"),
                    e["payload"].get("after"),
                )
                for e in recorded(self.app)
            ],
            [
                ("team.member_added", "Dan", None, "developer"),
                ("team.member_role_changed", "Dan", "developer", "maintainer"),
                ("team.member_removed", "Dan", "maintainer", None),
            ],
        )

        for event in recorded(self.app):
            self.assertEqual(event["actor"], "Ana")
            self.assertEqual(event["payload"]["team"], {"id": "t-core", "name": "Core"})
            self.assertNotIn("approved", event["payload"])

    def test_adding_with_the_role_already_held_records_nothing(self):
        members = "/api/v1/teams/t-core/members"
        body = {"user_id": "dan", "role": "developer"}
        self.client.post(members, json=body, headers=self.h())
        self.client.post(members, json=body, headers=self.h())

        self.assertEqual(len(recorded(self.app)), 1)


class ProtectionDefaultEventTest(AuditCase):
    def test_changing_the_default_records_before_and_after(self):
        res = self.client.put(
            "/api/v1/settings/protection", json={"enforce": False}, headers=self.h()
        )
        self.assertEqual(res.status_code, 200, res.text)
        self.client.put(
            "/api/v1/settings/protection", json={"enforce": False}, headers=self.h()
        )
        event = self.one("protection.default_changed")

        self.assertEqual(event["actor"], "Ana")
        self.assertEqual(event["payload"], {"before": True, "after": False})


class WhoReadsTheEventsTest(AuditCase):
    def setUp(self):
        super().setUp()
        self.team()
        self.client.delete("/api/v1/teams/t-core", headers=self.h())

    def test_only_owners_and_admins_read_them(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.client.get(EVENTS, headers=self.h())

                if role in ("owner", "admin"):
                    self.assertEqual(res.status_code, 200, res.text)
                    body = res.json()
                    self.assertEqual(body["total"], 1)
                    self.assertEqual(body["items"][0]["kind"], "team.deleted")
                    self.assertEqual(body["items"][0]["actor"], "Ana")
                    self.assertEqual(body["items"][0]["subject"], "Core")
                else:
                    self.assertEqual(res.status_code, 403, res.text)

    def test_a_token_limited_to_a_project_or_app_cannot_read_them(self):
        for scope in (
            "read write release admin project:p1",
            f"read admin org:{self.org['id']} project:p1 app:a1",
        ):
            with self.subTest(scope=scope):
                res = self.client.get(EVENTS, headers=self.h(self.token(scope)))

                self.assertEqual(res.status_code, 403, res.text)

    def test_an_admin_token_of_the_organization_reads_them(self):
        res = self.client.get(EVENTS, headers=self.h(self.token("read admin")))

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["total"], 1)

    def test_another_organization_sees_none_of_them(self):
        bob = self.outsider()

        for headers in ({}, {"X-Organization": self.org["id"]}):
            with self.subTest(headers=headers):
                res = self.client.get(EVENTS, headers={**self.h(bob), **headers})

                self.assertEqual(res.status_code, 200, res.text)
                self.assertEqual(
                    [(e["kind"], e["subject"]) for e in res.json()["items"]],
                    [("member.added", "Bob")],
                )

    def test_they_are_paged_newest_first(self):
        for n in range(3):
            self.team(f"t-{n}", f"Team {n}")
            self.client.delete(f"/api/v1/teams/t-{n}", headers=self.h())

        body = self.client.get(
            EVENTS, params={"page": 1, "per": 2}, headers=self.h()
        ).json()

        self.assertEqual(body["total"], 4)
        self.assertEqual([e["subject"] for e in body["items"]], ["Team 2", "Team 1"])

    def test_they_go_with_the_organization(self):
        from app.repositories.organization.removal import OrganizationRows

        with self.app.state.db.session() as s:
            OrganizationRows(s).forget(self.org["id"])

        self.assertEqual(recorded(self.app), [])


class ApprovedTeamChangeEventTest(TeamCase):
    def test_an_approved_change_is_recorded_as_the_requesters_and_approved(self):
        self.policy("team_membership")
        res = self.add()
        self.assertEqual(res.status_code, 202, res.text)
        id = res.json()["approval"]

        self.assertEqual(recorded(self.app), [])
        self.decide(id, self.bea)
        self.work()

        changed = self.client.put(
            f"{TEAM}/dan", json={"role": "deployer"}, headers=self.h()
        ).json()["approval"]
        self.decide(changed, self.bea)
        self.work()

        removed = self.client.delete(f"{TEAM}/dan", headers=self.h()).json()["approval"]
        self.decide(removed, self.bea)
        self.work()

        events = [e for e in recorded(self.app) if e["kind"].startswith("team.")]
        self.assertEqual(
            [(e["kind"], e["payload"]["approval"]) for e in events],
            [
                ("team.member_added", id),
                ("team.member_role_changed", changed),
                ("team.member_removed", removed),
            ],
        )

        for event in events:
            self.assertEqual(event["actor_id"], self.user_id)
            self.assertEqual(event["actor"], "Ana")
            self.assertEqual(event["subject"], "Dan")
            self.assertTrue(event["payload"]["approved"])


class ImportEventTest(ImportCase):
    def run_import(self, **body) -> dict:
        from app.services.jobs.worker import Worker

        queued = self.client.post(
            "/api/v1/import/github",
            json={"host_id": "gh", "organization": "acme", **body},
            headers=self.h(),
        )
        self.assertEqual(queued.status_code, 202, queued.text)
        Worker(self.app.state.db, self.app.state.secrets, "test").run(once=True)

        return self.client.get(
            f"/api/v1/jobs/{queued.json()['job']}", headers=self.h()
        ).json()

    def test_an_import_records_its_outcome_and_counts(self):
        done = self.run_import(repositories=["web"])
        self.assertEqual(done["status"], "done", done)
        (event,) = recorded(self.app, "organization.imported")

        self.assertEqual(event["actor_id"], self.user_id)
        self.assertEqual(event["subject"], "acme")
        self.assertEqual(event["payload"]["outcome"], "succeeded")
        self.assertEqual(event["payload"]["host_id"], "gh")
        self.assertEqual(
            event["payload"]["counts"]["apps"], len(done["result"]["apps"])
        )

    def test_a_failed_import_records_why(self):
        from action_platform.core.exception import ActionPlatformError
        from app.services.projects.organization_import import client

        def refused(creds):
            raise ActionPlatformError("GitHub refused the token")

        self.patch(client, "GithubDirectory", refused)

        self.run_import(repositories=["web"])
        events = recorded(self.app, "organization.imported")

        self.assertGreaterEqual(len(events), 1)
        self.assertEqual(events[0]["payload"]["outcome"], "failed")
        self.assertIn("refused the token", events[0]["payload"]["error"])

    def test_an_error_the_worker_retries_records_nothing_yet(self):
        from app.services.projects.organization_import import client

        def flaky(creds):
            raise ConnectionError("reset by peer")

        self.patch(client, "GithubDirectory", flaky)
        self.run_import(repositories=["web"])

        self.assertEqual(recorded(self.app, "organization.imported"), [])


class MemberRoleEventTest(AuditCase):
    def setUp(self):
        super().setUp()
        self.person("dan", "Dan")

    def promote(self, token: str | None = None):
        return self.client.patch(
            "/api/v1/members/dan",
            json={"role": "admin"},
            headers={**self.h(token), "X-Organization": self.org["id"]},
        )

    def test_a_role_change_records_who_changed_whose_role_before_and_after(self):
        res = self.promote()
        self.assertEqual(res.status_code, 200, res.text)
        event = self.one("member.role_changed")

        self.assertEqual(event["actor_id"], self.user_id)
        self.assertEqual(event["actor"], "Ana")
        self.assertEqual(event["subject"], "Dan")
        self.assertEqual(event["payload"]["member_id"], "dan")
        self.assertEqual(event["payload"]["email"], "dan@example.com")
        self.assertEqual(
            (event["payload"]["before"], event["payload"]["after"]),
            ("member", "admin"),
        )

    def test_the_same_role_again_records_nothing(self):
        self.promote()
        self.promote()

        self.assertEqual(len(recorded(self.app, "member.role_changed")), 1)

    def test_only_owners_and_admins_change_a_role_and_only_their_change_is_recorded(
        self,
    ):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                before = len(recorded(self.app, "member.role_changed"))
                self.client.patch(
                    "/api/v1/members/dan",
                    json={"role": "member"},
                    headers={**self.h(), "X-Organization": self.org["id"]},
                )
                res = self.promote()

                if role in ("owner", "admin"):
                    self.assertEqual(res.status_code, 200, res.text)
                    self.assertEqual(
                        recorded(self.app, "member.role_changed")[-1]["payload"][
                            "after"
                        ],
                        "admin",
                    )
                else:
                    self.assertEqual(res.status_code, 403, res.text)
                    self.assertEqual(
                        len(recorded(self.app, "member.role_changed")), before
                    )

    def test_a_token_limited_to_a_project_or_app_changes_nothing(self):
        for scope in (
            "read write release admin project:p1",
            f"read admin org:{self.org['id']} project:p1 app:a1",
        ):
            with self.subTest(scope=scope):
                res = self.promote(self.token(scope))

                self.assertEqual(res.status_code, 403, res.text)
                self.assertEqual(recorded(self.app, "member.role_changed"), [])

    def test_another_organizations_user_changes_nothing(self):
        res = self.promote(self.outsider())

        self.assertGreaterEqual(res.status_code, 400, res.text)
        self.assertEqual(recorded(self.app, "member.role_changed"), [])


class MemberCreatedEventTest(AuditCase):
    def create(self, token: str | None = None, organization: str | None = None):
        return self.client.post(
            "/api/auth/members",
            json={
                "organization_id": organization or self.org["id"],
                "name": "Eve",
                "email": "eve@example.com",
                "password": "password1",
                "role": "deployer",
            },
            headers=self.h(token),
        )

    def mine(self) -> list[dict]:
        return [
            e
            for e in recorded(self.app, "member.added")
            if e["organization_id"] == self.org["id"]
        ]

    def test_an_account_created_with_a_password_records_who_added_it(self):
        res = self.create()
        self.assertEqual(res.status_code, 201, res.text)
        (event,) = self.mine()

        self.assertEqual(event["actor_id"], self.user_id)
        self.assertEqual(event["actor"], "Ana")
        self.assertEqual(event["subject"], "Eve")
        self.assertEqual(event["payload"]["member_id"], res.json()["user_id"])
        self.assertEqual(event["payload"]["email"], "eve@example.com")
        self.assertEqual(event["payload"]["role"], "member")
        self.assertEqual(
            [(t["name"], t["role"]) for t in event["payload"]["teams"]],
            [("General", "deployer")],
        )
        self.assertNotIn("password", json.dumps(event))
        self.assertEqual(recorded(self.app, "invitation.created"), [])

    def test_only_owners_and_admins_create_one_and_only_theirs_is_recorded(self):
        for n, role in enumerate(ROLES):
            with self.subTest(role=role):
                self.as_role(role)
                res = self.client.post(
                    "/api/auth/members",
                    json={
                        "organization_id": self.org["id"],
                        "name": f"Eve {n}",
                        "email": f"eve{n}@example.com",
                        "password": "password1",
                        "role": "developer",
                    },
                    headers=self.h(),
                )
                subjects = [e["subject"] for e in self.mine()]

                if role in ("owner", "admin"):
                    self.assertEqual(res.status_code, 201, res.text)
                    self.assertIn(f"Eve {n}", subjects)
                else:
                    self.assertEqual(res.status_code, 403, res.text)
                    self.assertNotIn(f"Eve {n}", subjects)

    def test_a_limited_token_creates_nobody(self):
        for scope in (
            "read write release admin project:p1",
            f"read admin org:{self.org['id']} project:p1 app:a1",
        ):
            with self.subTest(scope=scope):
                res = self.create(self.token(scope))

                self.assertGreaterEqual(res.status_code, 400, res.text)
                self.assertEqual(self.mine(), [])

    def test_another_organizations_user_creates_nobody(self):
        res = self.create(self.outsider())

        self.assertEqual(res.status_code, 403, res.text)
        self.assertEqual(self.mine(), [])


class ImportSeatEventsTest(ImportCase):
    run_import = ImportEventTest.run_import

    def account(self, email: str, name: str) -> str:
        from app.core.db.models import User

        with self.app.state.db.session() as s:
            s.add(User(id=f"u-{name.lower()}", name=name, email=email))

        return f"u-{name.lower()}"

    def test_each_invitation_is_recorded_with_the_teams_it_ends_with(self):
        done = self.run_import(teams=["platform"], people=["bob"])
        self.assertEqual(done["status"], "done", done)
        (event,) = recorded(self.app, "invitation.created")

        self.assertEqual(event["actor_id"], self.user_id)
        self.assertEqual(event["subject"], "bob@example.com")
        self.assertEqual(event["payload"]["imported_from"], "acme")
        self.assertEqual(
            sorted(t["name"] for t in event["payload"]["teams"]),
            ["General", "Platform"],
        )
        self.assertEqual(len(recorded(self.app, "organization.imported")), 1)

    def test_an_account_seated_by_the_import_and_its_team_seats_are_recorded(self):
        bob = self.account("bob@example.com", "Bob")
        done = self.run_import(
            teams=["platform"],
            people=["bob"],
            roles={"team_maintainer": "deployer"},
        )
        self.assertEqual(done["status"], "done", done)

        (joined,) = recorded(self.app, "member.added")
        self.assertEqual(joined["actor_id"], self.user_id)
        self.assertEqual(joined["subject"], "Bob")
        self.assertEqual(joined["payload"]["member_id"], bob)
        self.assertEqual(joined["payload"]["imported_from"], "acme")
        self.assertEqual(
            [(t["name"], t["role"]) for t in joined["payload"]["teams"]],
            [("General", "deployer")],
        )

        seats = {e["subject"]: e for e in recorded(self.app, "team.member_added")}
        self.assertEqual(seats["Bob"]["payload"]["team"]["name"], "Platform")
        self.assertEqual(seats["Bob"]["payload"]["after"], "deployer")
        self.assertEqual(seats["Bob"]["payload"]["imported_from"], "acme")
        self.assertEqual(seats["Bob"]["actor_id"], self.user_id)
        self.assertEqual(recorded(self.app, "invitation.created"), [])

    def test_invitations_issued_before_a_failed_teams_step_are_still_recorded(self):
        from tests.test_import_github import FakeGithub

        def broken(self, login):
            raise ConnectionError("reset by peer")

        self.patch(FakeGithub, "teams", broken)
        self.run_import(teams=["platform"], people=["bob"])

        self.assertEqual(
            [e["subject"] for e in recorded(self.app, "invitation.created")],
            ["bob@example.com"],
        )

    def test_a_failed_teams_step_keeps_nothing_it_wrote_after_the_last_checkpoint(
        self,
    ):
        from app.core.db.models import Team
        from app.services.projects.organization_import import teams

        def broken(self, team, repositories, projects_by_repo):
            raise RuntimeError("host went away")

        self.patch(teams.TeamImporter, "_assign", broken)
        self.run_import(teams=["platform"], people=["bob"])

        with self.app.state.db.session() as s:
            self.assertIsNone(s.query(Team).filter(Team.name == "Platform").first())

        self.assertEqual(
            [e["subject"] for e in recorded(self.app, "invitation.created")],
            ["bob@example.com"],
        )
        self.assertEqual(recorded(self.app, "team.member_added"), [])
