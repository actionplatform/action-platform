"""The remote MCP tools against the real API: the Remote client's requests go through a TestClient, so every tool meets the gate, the routes and their permission checks."""

from __future__ import annotations

import asyncio
import io
import json
import unittest
import urllib.error
from email.message import Message
from typing import Any

from app.services.jobs.kinds import Kind
from tests.test_access import GateCase

try:
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:
    ToolError = None

SERVER = "http://testserver"


def worker_waits(case, run: bool = True) -> None:
    """Make a tool's wait for a job end at once: the worker runs the queued jobs first, or not at all."""
    from action_platform.remote.client import Remote
    from app.services.jobs.worker import Worker

    def wait(remote, id, timeout=0):
        if run:
            Worker(case.app.state.db, case.app.state.secrets, "test").run(once=True)

        return remote.job(id)

    case.patch(Remote, "wait_job", wait)


FULL = "read,write,release,admin"


class Answer:
    def __init__(self, body: bytes) -> None:
        self.body = body
        self.headers = Message()

    def read(self) -> bytes:
        return self.body

    def __enter__(self) -> Answer:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


@unittest.skipUnless(ToolError, "mcp is not installed")
class RemoteToolsCase(GateCase):
    def setUp(self):
        super().setUp()
        from action_platform.remote import client

        def urlopen(req, timeout=None):
            res = self.client.request(
                req.get_method(),
                req.full_url.removeprefix(SERVER),
                content=req.data,
                headers=dict(req.header_items()),
            )

            if res.status_code >= 400:
                raise urllib.error.HTTPError(
                    req.full_url,
                    res.status_code,
                    res.reason_phrase,
                    res.headers,
                    io.BytesIO(res.content),
                )

            return Answer(res.content)

        self.patch(client.destination, "urlopen", urlopen)

    def server(self, scope: str = FULL, token: str | None = None):
        from action_platform.mcp.server import REMOTE_INSTRUCTIONS, MCPServer
        from action_platform.mcp.tools import remote as remote_tools
        from action_platform.remote.client import Remote

        server = MCPServer("action-platform", instructions=REMOTE_INSTRUCTIONS)
        self.remote = Remote(SERVER, token or self.token(scope))
        remote_tools.register(server, self.remote, admin=True)

        return server

    def call(self, server, tool: str, **args: Any) -> Any:
        result = asyncio.run(server.call_tool(tool, args))

        if result.structured_content:
            content = result.structured_content

            return content["result"] if set(content) == {"result"} else content

        return json.loads(result.content[0].text)

    def refused(self, server, tool: str, **args: Any) -> str:
        with self.assertRaises(ToolError) as caught:
            asyncio.run(server.call_tool(tool, args))

        return str(caught.exception)

    def join(self, email: str, role: str = "developer") -> str:
        invited = self.client.post(
            "/api/v1/invitations",
            json={"email": email, "role": role},
            headers=self.h(),
        ).json()
        signed = self.client.post(
            "/api/auth/sign-up",
            json={
                "name": email.split("@", maxsplit=1)[0],
                "email": email,
                "password": "password1",
                "invitation_id": invited["id"],
            },
        ).json()
        accepted = self.client.post(
            f"/api/auth/invitations/{invited['id']}/accept",
            headers={"X-Session-Token": signed["session"]["token"]},
        )
        assert accepted.status_code == 200, accepted.text

        return signed["user"]["id"]


class InvitationToolsTest(RemoteToolsCase):
    def test_invite_list_and_cancel(self):
        server = self.server()
        core = self.call(server, "create_team", name="Core")

        sent = self.call(
            server,
            "invite_member",
            email="Bob@example.com",
            role="member",
            teams=[{"team_id": core["id"], "role": "deployer"}],
        )

        self.assertEqual((sent["email"], sent["role"]), ("bob@example.com", "member"))
        self.assertEqual(
            [(t["name"], t["role"]) for t in sent["team_roles"]],
            [("Core", "deployer")],
        )
        self.assertEqual(sent["link"], f"{SERVER}/invite/{sent['id']}")
        (row,) = self.call(server, "list_invitations")
        self.assertEqual(row["id"], sent["id"])
        self.assertEqual(row["inviter"], "Ana")
        self.assertEqual(
            self.call(server, "cancel_invitation", id=sent["id"]), {"ok": True}
        )
        self.assertEqual(self.call(server, "list_invitations"), [])

    def test_a_role_outside_the_list_never_reaches_the_platform(self):
        server = self.server()

        self.assertIn(
            "role", self.refused(server, "invite_member", email="b@x.io", role="god")
        )
        self.assertEqual(self.call(server, "list_invitations"), [])

    def test_a_team_role_is_not_an_invitation_role(self):
        server = self.server()

        self.assertIn(
            "role", self.refused(server, "invite_member", email="b@x.io", role="viewer")
        )
        self.assertEqual(self.call(server, "list_invitations"), [])

    def test_a_member_needs_a_team_and_an_admin_does_not(self):
        server = self.server()

        self.assertIn(
            "team",
            self.refused(server, "invite_member", email="b@x.io", role="member"),
        )
        self.assertEqual(
            self.call(server, "invite_member", email="c@x.io", role="admin")["role"],
            "admin",
        )

    def test_a_token_without_admin_scope_is_refused(self):
        server = self.server("read,write,release")

        for tool, args in (
            ("list_invitations", {}),
            ("invite_member", {"email": "b@x.io", "role": "member"}),
            ("cancel_invitation", {"id": "nope"}),
        ):
            with self.subTest(tool=tool):
                self.assertIn("org.manage", self.refused(server, tool, **args))

    def test_a_developer_is_refused(self):
        self.join("dev@example.com")
        dev = self.client.post(
            "/api/auth/sign-in",
            json={"email": "dev@example.com", "password": "password1"},
        ).json()["session"]["token"]
        minted = self.client.post(
            "/api/v1/tokens",
            json={"scope": "read,write", "name": "t"},
            headers=self.h(dev),
        ).json()["token"]
        server = self.server(token=minted)

        self.assertIn(
            "lacks org.manage",
            self.refused(server, "invite_member", email="c@x.io", role="admin"),
        )


class TeamRoleToolsTest(RemoteToolsCase):
    def setUp(self):
        super().setUp()
        self.admin = self.server()
        self.core = self.call(self.admin, "create_team", name="Core")["id"]
        self.web = self.call(self.admin, "create_team", name="Web")["id"]
        self.bob = self.join_team("bob@example.com", self.core, "maintainer")

    def join_team(self, email: str, team_id: str, role: str) -> str:
        invited = self.call(
            self.admin,
            "invite_member",
            email=email,
            role="member",
            teams=[{"team_id": team_id, "role": role}],
        )
        signed = self.client.post(
            "/api/auth/sign-up",
            json={
                "name": email.split("@", maxsplit=1)[0],
                "email": email,
                "password": "password1",
                "invitation_id": invited["id"],
            },
        ).json()
        self.client.post(
            f"/api/auth/invitations/{invited['id']}/accept",
            headers={"X-Session-Token": signed["session"]["token"]},
        )

        return signed["user"]["id"]

    def as_member(self, email: str):
        session = self.client.post(
            "/api/auth/sign-in", json={"email": email, "password": "password1"}
        ).json()["session"]["token"]
        minted = self.client.post(
            "/api/v1/tokens", json={"scope": FULL, "name": "t"}, headers=self.h(session)
        ).json()["token"]

        return self.server(token=minted)

    def test_whoami_shows_the_organization_role_and_each_team_role(self):
        who = self.call(self.as_member("bob@example.com"), "whoami")

        self.assertEqual(who["role"], "Member")
        self.assertEqual(
            [(t["name"], t["role"]) for t in who["teams"]], [("Core", "maintainer")]
        )
        self.assertEqual(self.call(self.admin, "whoami")["teams"], [])

    def test_list_members_and_teams_carry_the_team_roles(self):
        bob = next(
            m
            for m in self.call(self.admin, "list_members")
            if m["email"] == "bob@example.com"
        )
        core = next(
            t for t in self.call(self.admin, "list_teams") if t["id"] == self.core
        )

        self.assertEqual(bob["role"], "member")
        self.assertEqual(
            [(t["name"], t["role"]) for t in bob["teams"]], [("Core", "maintainer")]
        )
        self.assertEqual(
            [(m["email"], m["role"]) for m in core["members"]],
            [("bob@example.com", "maintainer")],
        )

    def test_set_team_member_role_changes_the_role_in_that_team_only(self):
        self.call(
            self.admin,
            "add_team_member",
            team_id=self.web,
            user_id=self.bob,
            role="viewer",
        )

        self.assertEqual(
            self.call(
                self.admin,
                "set_team_member_role",
                team_id=self.core,
                user_id=self.bob,
                role="developer",
            ),
            {"ok": True},
        )

        bob = next(
            m for m in self.call(self.admin, "list_members") if m["user_id"] == self.bob
        )
        self.assertEqual(
            {t["name"]: t["role"] for t in bob["teams"]},
            {"Core": "developer", "Web": "viewer"},
        )

    def test_a_maintainer_manages_their_own_team_only(self):
        carol = self.join_team("carol@example.com", self.core, "viewer")
        server = self.as_member("bob@example.com")

        self.assertEqual(
            self.call(
                server,
                "set_team_member_role",
                team_id=self.core,
                user_id=carol,
                role="deployer",
            ),
            {"ok": True},
        )
        self.assertEqual(
            self.call(
                server,
                "add_team_member",
                team_id=self.core,
                user_id=carol,
                role="developer",
            ),
            {"ok": True},
        )
        self.assertIn(
            "maintainer of the team",
            self.refused(
                server,
                "set_team_member_role",
                team_id=self.web,
                user_id=carol,
                role="viewer",
            ),
        )
        self.assertIn(
            "lacks org.manage",
            self.refused(server, "invite_member", email="d@x.io", role="admin"),
        )

    def test_a_developer_cannot_manage_a_team(self):
        carol = self.join_team("carol@example.com", self.core, "developer")
        server = self.as_member("carol@example.com")

        self.assertIn(
            "maintainer of the team",
            self.refused(
                server,
                "set_team_member_role",
                team_id=self.core,
                user_id=carol,
                role="maintainer",
            ),
        )

    def test_an_organization_role_is_not_a_team_role(self):
        self.assertIn(
            "role",
            self.refused(
                self.admin,
                "set_team_member_role",
                team_id=self.core,
                user_id=self.bob,
                role="admin",
            ),
        )
        self.assertIn(
            "'admin' or 'member'",
            self.refused(
                self.admin, "set_member_role", user_id=self.bob, role="deployer"
            ),
        )

    def test_a_token_without_admin_scope_cannot_change_a_team_role(self):
        server = self.server("read,write,release")

        self.assertIn(
            "team.manage",
            self.refused(
                server,
                "set_team_member_role",
                team_id=self.core,
                user_id=self.bob,
                role="viewer",
            ),
        )

    def test_create_project_names_the_owning_team(self):
        owned = self.call(self.admin, "create_project", name="Shop", team_id=self.web)
        loose = self.call(self.admin, "create_project", name="Loose")

        rows = {p["id"]: p for p in self.call(self.admin, "list_projects")}
        self.assertEqual(rows[owned["id"]]["team"]["name"], "Web")
        self.assertIsNone(rows[loose["id"]]["team"])

    def test_a_maintainer_creates_projects_for_their_team_and_sees_only_theirs(self):
        self.call(self.admin, "create_project", name="Other", team_id=self.web)
        server = self.as_member("bob@example.com")

        self.assertIn("team", self.refused(server, "create_project", name="NoTeam"))
        self.assertIn(
            "maintainer of the team",
            self.refused(server, "create_project", name="Wrong", team_id=self.web),
        )
        made = self.call(server, "create_project", name="Mine", team_id=self.core)

        self.assertEqual(
            [p["id"] for p in self.call(server, "list_projects")], [made["id"]]
        )


class OwnerInvitationTest(RemoteToolsCase):
    def test_only_an_owner_invites_an_owner(self):
        self.join("bob@example.com", role="admin")
        bob = self.client.post(
            "/api/auth/sign-in",
            json={"email": "bob@example.com", "password": "password1"},
        ).json()["session"]["token"]
        minted = self.client.post(
            "/api/v1/tokens", json={"scope": FULL, "name": "t"}, headers=self.h(bob)
        ).json()["token"]

        self.assertIn(
            "only an owner",
            self.refused(
                self.server(token=minted),
                "invite_member",
                email="bob+2@example.com",
                role="owner",
            ),
        )
        self.assertEqual(
            self.call(self.server(), "invite_member", email="c@x.io", role="owner")[
                "role"
            ],
            "owner",
        )


class MemberRemovalToolsTest(RemoteToolsCase):
    def test_remove_from_a_team_then_from_the_organization(self):
        bob = self.join("bob@example.com")
        server = self.server()
        team = self.call(server, "create_team", name="Core")
        self.call(server, "add_team_member", team_id=team["id"], user_id=bob)

        self.assertEqual(
            self.call(server, "remove_team_member", team_id=team["id"], user_id=bob),
            {"ok": True},
        )
        row = next(t for t in self.call(server, "list_teams") if t["name"] == "Core")
        self.assertEqual(row["members"], [])
        self.assertEqual(self.call(server, "remove_member", user_id=bob), {"ok": True})
        self.assertEqual(
            [m["email"] for m in self.call(server, "list_members")],
            ["ana@example.com"],
        )

    def test_a_member_leaves_on_their_own(self):
        self.join("bob@example.com")
        bob_session = self.client.post(
            "/api/auth/sign-in",
            json={"email": "bob@example.com", "password": "password1"},
        ).json()["session"]["token"]
        minted = self.client.post(
            "/api/v1/tokens",
            json={"scope": "read,write", "name": "t"},
            headers=self.h(bob_session),
        ).json()["token"]

        self.assertEqual(
            self.call(self.server(token=minted), "leave_organization"), {"ok": True}
        )
        self.assertEqual(
            [m["email"] for m in self.call(self.server(), "list_members")],
            ["ana@example.com"],
        )

    def test_the_last_owner_cannot_leave(self):
        self.assertIn(
            "at least one owner",
            self.refused(self.server(), "leave_organization"),
        )

    def test_only_an_owner_removes_an_owner(self):
        bob = self.join("bob@example.com", role="admin")
        bob_session = self.client.post(
            "/api/auth/sign-in",
            json={"email": "bob@example.com", "password": "password1"},
        ).json()["session"]["token"]
        minted = self.client.post(
            "/api/v1/tokens",
            json={"scope": FULL, "name": "t"},
            headers=self.h(bob_session),
        ).json()["token"]
        server = self.server(token=minted)

        self.assertIn(
            "only an owner",
            self.refused(server, "remove_member", user_id=self.user_id),
        )
        self.assertNotEqual(bob, self.user_id)

    def test_a_token_without_admin_scope_is_refused(self):
        bob = self.join("bob@example.com")
        server = self.server("read,write,release")

        self.assertIn("org.manage", self.refused(server, "remove_member", user_id=bob))
        self.assertIn(
            "team.manage",
            self.refused(server, "remove_team_member", team_id="t", user_id=bob),
        )


class PluginOptionsClientTest(RemoteToolsCase):
    def test_round_trip_through_the_public_methods(self):
        from action_platform.remote.client import Remote

        remote = Remote(SERVER, self.token(FULL))

        saved = remote.set_plugin_options("aws-lambda", {"region": "us-east-1"})

        self.assertEqual(saved.options, {"region": "us-east-1"})
        self.assertEqual(remote.plugin_options("aws-lambda").options, saved.options)

    def test_a_slug_the_image_does_not_run_is_refused(self):
        from action_platform.remote.client import Remote, RemoteError

        remote = Remote(SERVER, self.token(FULL))

        for call in (
            lambda: remote.plugin_options("nope"),
            lambda: remote.set_plugin_options("nope", {"api_key": "x"}),
        ):
            with self.assertRaises(RemoteError) as caught:
                call()

            self.assertEqual(caught.exception.status, 404)
            self.assertIn("nope", caught.exception.detail)


class AppToolsCase(RemoteToolsCase):
    def setUp(self):
        super().setUp()
        self.registry_id = self.register()


class ScopeToolsTest(AppToolsCase):
    def test_update_keeps_what_is_not_given_and_delete_removes(self):
        self.scopes("dev", "prod")
        server = self.server()

        updated = self.call(
            server,
            "update_scope",
            id=self.registry_id,
            name="prod",
            criticality="critical",
        )
        self.assertEqual(
            {s["name"]: (s["kind"], s["criticality"]) for s in updated["items"]},
            {"dev": ("web", "test"), "prod": ("web", "critical")},
        )

        left = self.call(server, "delete_scope", id=self.registry_id, name="dev")
        self.assertEqual([s["name"] for s in left["items"]], ["prod"])

    def test_a_read_only_token_cannot_change_scopes(self):
        self.scopes("prod")
        server = self.server("read")

        for tool, args in (
            ("update_scope", {"name": "prod", "criticality": "low"}),
            ("delete_scope", {"name": "prod"}),
        ):
            with self.subTest(tool=tool):
                self.assertIn(
                    "project.manage",
                    self.refused(server, tool, id=self.registry_id, **args),
                )


class ReadinessAndJobToolsTest(AppToolsCase):
    def setUp(self):
        super().setUp()
        from action_platform.core.context import Check
        from app.core.db.models import Release
        from app.repositories.releases import ReadinessStore, ReleaseStore

        self.scopes("dev", "prod")

        with self.app.state.db.session() as s:
            release = ReleaseStore(s).ensure("a1", "v1.2.3", "git")
            s.flush()
            ReadinessStore(s).done(
                s.get(Release, release.id),
                "prod",
                [
                    Check(
                        "aws.permissions",
                        False,
                        "may not lambda:GetLayerVersion",
                        fix="grant it",
                    )
                ],
                "j0",
            )

    def test_readiness_shows_the_checks_the_web_shows(self):
        server = self.server()

        (row,) = self.call(
            server, "release_readiness", id=self.registry_id, tag="1.2.3", scope="prod"
        )

        self.assertEqual((row["stage"], row["verdict"]), ("prod", "blocked"))
        self.assertEqual(row["checks"][0]["id"], "aws.permissions")
        self.assertEqual(row["checks"][0]["fix"], "grant it")
        self.assertEqual(
            self.call(
                server,
                "release_readiness",
                id=self.registry_id,
                tag="v1.2.3",
                scope="dev",
            ),
            [],
        )

    def test_the_fix_prompt_is_the_markdown_of_the_release_page(self):
        server = self.server("read")

        text = self.call(
            server,
            "readiness_fix_prompt",
            id=self.registry_id,
            tag="1.2.3",
            scope="prod",
        )

        self.assertIn("# Unblock release v1.2.3 of", text)
        self.assertIn("`aws.permissions`", text)
        self.assertIn("Fix the check reports: grant it", text)
        self.assertIn("`releases_recheck`", text)
        never = self.call(
            server,
            "readiness_fix_prompt",
            id=self.registry_id,
            tag="v1.2.3",
            scope="dev",
        )
        self.assertIn("never checked", never)

    def test_recheck_still_running_answers_a_status_without_a_job(self):
        worker_waits(self, run=False)
        server = self.server()

        queued = self.call(
            server, "recheck_readiness", id=self.registry_id, tag="v1.2.3", scope="dev"
        )

        self.assertEqual(queued["status"], "queued")
        self.assertIn("releases_readiness", queued["message"])
        self.assertNotIn("jobs", queued)
        self.assertNotIn("job", queued)

    def test_recheck_needs_app_release(self):
        server = self.server("read,write")

        self.assertIn(
            "app.release",
            self.refused(
                server, "recheck_readiness", id=self.registry_id, tag="v1.2.3"
            ),
        )

    def test_a_blocked_release_is_refused_by_deploy(self):
        server = self.server()

        self.assertIn(
            "not deployable to prod",
            self.refused(
                server,
                "deploy",
                id=self.registry_id,
                stage="prod",
                version="1.2.3",
                dry_run=False,
                background=True,
            ),
        )

    def test_a_background_deploy_answers_with_a_job_whose_log_can_be_followed(self):
        from sqlalchemy import select

        from action_platform.runtime.logging import emit
        from app.core.db.models import Job
        from app.services.jobs import registry
        from app.services.jobs.worker import Worker

        server = self.server()

        queued = self.call(
            server,
            "deploy",
            id=self.registry_id,
            stage="dev",
            version="1.2.3",
            dry_run=False,
            background=True,
        )
        self.assertEqual(queued["status"], "queued")
        self.assertNotIn("job", queued)

        with self.app.state.db.session() as s:
            job_id = s.scalars(select(Job.id).where(Job.kind == Kind.DEPLOY)).one()

        def fake(payload):
            emit("$ sam deploy")
            emit("Successfully created/updated stack")

            return {"ok": True}

        original = registry._factories["deploy"]
        registry.register("deploy", lambda s: fake)

        try:
            Worker(self.app.state.db, self.app.state.secrets, "test").run(once=True)
        finally:
            registry.register("deploy", original)

        logs = self.call(server, "job_logs", job_id=job_id)
        lines = [row["line"] for row in logs["lines"]]

        self.assertIn("$ sam deploy", lines)
        self.assertTrue(logs["finished"])
        self.assertEqual(
            self.call(server, "job_logs", job_id=job_id, after=logs["next"])["lines"],
            [],
        )
        self.assertEqual(
            self.call(server, "job_status", job_id=job_id)["status"], "done"
        )

    def test_a_job_of_another_organization_is_not_found(self):
        server = self.server()

        self.assertIn("no such job", self.refused(server, "job_status", job_id="nope"))


class CiToolsTest(AppToolsCase):
    def test_connect_an_existing_jenkins_job_and_run_it(self):
        from unittest import mock

        from action_platform.core.context import Run, RunRef

        self.setenv("ACME_JENKINS_TOKEN", "tok")
        server = self.server()

        host = self.call(
            server,
            "add_ci_host",
            base_url="https://ci.acme.io/",
            token_env="ACME_JENKINS_TOKEN",
            username="ada",
        )
        self.assertEqual(
            (host["kind"], host["base_url"]), ("jenkins", "https://ci.acme.io")
        )
        self.assertEqual(
            [h["id"] for h in self.call(server, "list_ci_hosts")], [host["id"]]
        )

        with mock.patch(
            "tests.support.ServerRunner.test",
            return_value=None,
        ):
            self.assertEqual(
                self.call(server, "test_ci_host", id=host["id"]),
                {"ok": True, "error": None},
            )

        link = self.call(
            server,
            "set_app_ci",
            id=self.registry_id,
            ci_host=host["id"],
            job="team/app",
        )
        self.assertEqual(
            link,
            {
                "kind": "jenkins",
                "ci_host_id": host["id"],
                "job": "team/app",
                "deploys": False,
            },
        )

        with (
            mock.patch(
                "tests.support.ServerRunner.start",
                return_value=RunRef(
                    id="8", url="https://ci.acme.io/job/team/job/app/8/"
                ),
            ) as start,
            mock.patch(
                "tests.support.ServerRunner.runs",
                return_value=[Run(number=8, status="running", branch="main")],
            ),
        ):
            started = self.call(server, "run_ci", id=self.registry_id, ref="main")
            synced = self.call(server, "get_app_ci", id=self.registry_id, sync=True)

        self.assertEqual(started["id"], "8")
        self.assertEqual(start.call_args.args[1], "main")
        self.assertEqual([r["number"] for r in synced["runs"]], [8])
        self.assertEqual(
            self.call(server, "get_app_ci", id=self.registry_id)["link"]["job"],
            "team/app",
        )

    def test_ci_changes_follow_the_role_and_the_scope(self):
        self.setenv("ACME_JENKINS_TOKEN", "tok")
        server = self.server("read,write,release")

        self.assertIn(
            "connect.manage",
            self.refused(
                server,
                "add_ci_host",
                base_url="https://ci.acme.io",
                token_env="ACME_JENKINS_TOKEN",
            ),
        )

        reader = self.server("read")
        self.assertIn(
            "app.release",
            self.refused(reader, "set_app_ci", id=self.registry_id, job="x"),
        )
        self.assertIn(
            "app.flow", self.refused(reader, "run_ci", id=self.registry_id, ref="main")
        )


class HostToolsTest(AppToolsCase):
    def setUp(self):
        super().setUp()
        from app.core.auth.crypto import Sealer
        from app.core.db.models import SourceHost

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    token_encrypted=Sealer(self.app.state.secrets).seal("t"),
                )
            )

    def test_list_hosts_and_point_an_app_at_one(self):
        server = self.server()

        (row,) = self.call(server, "list_hosts")
        self.assertEqual((row["id"], row["kind"]), ("h1", "github"))
        self.assertNotIn("token", row)
        self.assertEqual(
            self.call(server, "set_app_host", id=self.registry_id, host="h1"),
            {"source_host_id": "h1"},
        )
        self.assertIn(
            "host not found",
            self.refused(server, "set_app_host", id=self.registry_id, host="nope"),
        )

    def test_a_read_only_token_cannot_point_an_app_elsewhere(self):
        self.assertIn(
            "project.manage",
            self.refused(
                self.server("read"), "set_app_host", id=self.registry_id, host="h1"
            ),
        )

    def test_the_adoption_prompt_is_the_plan_of_the_latest_dry_run(self):
        import json

        from app.core.db.models import Job

        plan = {
            "type": "web",
            "language": "python",
            "ci": "github",
            "detected_ci": [],
            "created": ["platform.toml"],
            "kept": ["README.md"],
            "warnings": [
                "Jenkinsfile found; installing github CI files runs a second CI next to it"
            ],
            "version": "1.0.0",
            "version_source": "tag v1.0.0",
            "base": "main",
            "branch": "chore/platform",
        }

        with self.app.state.db.session() as s:
            s.add(
                Job(
                    id="j1",
                    kind="install",
                    status="done",
                    organization_id=self.org["id"],
                    payload=json.dumps({"project_id": "p1"}),
                    result=json.dumps(
                        {
                            "dry_run": True,
                            "apps": [
                                {
                                    "app_id": "a1",
                                    "name": "demo",
                                    "state": "missing",
                                    "plan": plan,
                                }
                            ],
                        }
                    ),
                )
            )

        server = self.server("read")
        self.assertIn(
            "project.manage",
            self.refused(server, "adoption_prompt", id=self.registry_id),
        )

        text = self.call(self.server(), "adoption_prompt", id=self.registry_id)

        self.assertIn("# Install the platform on demo", text)
        self.assertIn("## Warnings to resolve", text)
        self.assertIn(
            "action-platform install --type web --language python --ci github --version 1.0.0",
            text,
        )


class ImportToolsTest(RemoteToolsCase):
    def setUp(self):
        super().setUp()
        from app.core.auth.crypto import Sealer
        from app.core.db.models import SourceHost
        from app.services.projects.organization_import import client, context
        from tests.test_import_github import FakeGithub

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="gh",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    token_encrypted=Sealer(self.app.state.secrets).seal("t"),
                )
            )

        fake = FakeGithub(self.url)
        self.patch(client, "GithubDirectory", lambda creds: fake)
        url = self.url

        class KnownUrl:
            def __init__(self, value):
                self.value = value

            @property
            def path(self):
                return "acme/web" if self.value == url else None

        self.patch(context, "GitUrl", KnownUrl)

    def test_preview_then_import_waits_and_answers_what_it_did(self):
        server = self.server()

        self.assertEqual(
            [
                o["login"]
                for o in self.call(server, "list_import_organizations", host="gh")[
                    "organizations"
                ]
            ],
            ["ana", "acme"],
        )
        preview = self.call(
            server, "preview_organization_import", host="gh", login="acme"
        )
        self.assertEqual(
            {p["login"]: p["status"] for p in preview["people"]},
            {"ana": "member", "bob": "invitable", "ghost": "no_email"},
        )

        worker_waits(self)
        done = self.call(
            server,
            "import_organization",
            host="gh",
            login="acme",
            repositories=["acme/web"],
            teams=["platform"],
            people=["bob"],
        )

        self.assertEqual(done["projects"], ["web"])
        self.assertEqual(done["invitations"], ["bob@example.com"])
        self.assertEqual(
            [i["email"] for i in self.call(server, "list_invitations")],
            ["bob@example.com"],
        )

    def test_import_needs_org_manage_and_an_admin_scope(self):
        server = self.server("read,write,release")

        for tool, args in (
            ("list_import_organizations", {"host": "gh"}),
            ("preview_organization_import", {"host": "gh", "login": "acme"}),
            (
                "import_organization",
                {"host": "gh", "login": "acme", "repositories": []},
            ),
        ):
            with self.subTest(tool=tool):
                self.assertIn("org.manage", self.refused(server, tool, **args))


class LocalHostedToolsTest(AppToolsCase):
    """The local server's tools that reach the platform the CLI is logged in to."""

    def setUp(self):
        super().setUp()
        from action_platform.mcp import build
        from action_platform.remote.client import Remote
        from app.repositories.configuration.config_store import ConfigStore

        ConfigStore(self.app.state.db).set(
            self.registry_id,
            {
                "project": {"name": "demo"},
                "deploy": {
                    "targets": [
                        {
                            "name": "pypi",
                            "kind": "pypi",
                            "run_by": "github_actions",
                            "workflow": "publish.yml",
                            "package": "demo",
                        }
                    ]
                },
            },
        )
        self.scope = FULL
        self.patch(
            Remote,
            "from_credentials",
            classmethod(lambda cls, server=None: cls(SERVER, self.token(self.scope))),
        )
        self.local = build(admin=True)
        self.checkout = self.tmp_path / "checkout"
        self.checkout.mkdir()
        (self.checkout / "platform.toml").write_text(
            '[project]\nname = "demo"\n', encoding="utf-8"
        )

    def test_record_deployment_finds_the_checkout_on_the_platform(self):
        row = self.call(
            self.local,
            "record_deployment",
            target="pypi",
            version="1.0.0",
            url="https://pypi.org/p/demo",
            project=str(self.checkout),
        )

        self.assertEqual(
            (row["target"], row["version"], row["executor"], row["status"]),
            ("pypi", "1.0.0", "manual", "success"),
        )
        self.assertIn(
            "nope",
            self.refused(
                self.local, "record_deployment", target="pypi", version="1", app="nope"
            ),
        )

    def test_record_deployment_refuses_a_target_the_app_does_not_have(self):
        self.assertIn(
            "nope",
            self.refused(
                self.local,
                "record_deployment",
                target="nope",
                version="1.0.0",
                app="demo",
            ),
        )

    def test_record_deployment_needs_app_release(self):
        self.scope = "read,write"

        self.assertIn(
            "app.release",
            self.refused(
                self.local, "record_deployment", target="pypi", version="1", app="demo"
            ),
        )

    def test_job_logs_reads_the_hosted_job(self):
        from app.services.jobs import JobQueue

        job = JobQueue(self.app.state.db).enqueue(
            Kind.DEPLOY, {}, organization_id=self.org["id"], app_id="a1"
        )

        logs = self.call(self.local, "job_logs", job_id=job.id)

        self.assertEqual((logs["lines"], logs["finished"]), ([], False))


class GitflowToolsTest(RemoteToolsCase):
    def test_the_fix_prompt_is_the_markdown_of_the_audit(self):
        from app.repositories.workspace.snapshots import SnapshotStore

        registry_id = self.register()
        self.client.get(f"/api/v1/apps/{registry_id}", headers=self.h())
        store = SnapshotStore(self.app.state.db)
        data, _ = store.get(registry_id)
        data["gitflow"] = {
            "branch": "login-fix",
            "problems": [
                "branch 'login-fix' is not git-flow: use <kind>/<code>[-slug]",
                "not a conventional commit: 'Fix login'",
            ],
            "checked_commits": 1,
            "ok": False,
        }
        store.set(registry_id, data)
        server = self.server("read")

        text = self.call(server, "gitflow_fix_prompt", id="a1")

        self.assertIn("## Rename the branch", text)
        self.assertIn("`branches_audit`", text)
        self.assertIn("not a conventional commit", text)
        self.assertIn(
            "not found", self.refused(server, "gitflow_fix_prompt", id="nope")
        )


class RollbackPromptToolTest(RemoteToolsCase):
    def test_the_rollback_prompt_is_the_markdown_of_the_target(self):
        from app.repositories.configuration.config_store import ConfigStore

        registry_id = self.register()
        ConfigStore(self.app.state.db).set(
            registry_id,
            {
                "project": {"name": "demo"},
                "deploy": {"targets": [{"name": "lambda", "kind": "aws/lambda"}]},
            },
        )
        server = self.server("read")

        text = self.call(server, "rollback_prompt", id=registry_id, target="lambda")

        self.assertIn("# Roll back `lambda`", text)
        self.assertIn("No successful deployment", text)
        self.assertIn(
            "no deploy target",
            self.refused(server, "rollback_prompt", id=registry_id, target="nope"),
        )


class ProjectContextToolTest(RemoteToolsCase):
    def test_the_context_prompt_is_the_markdown_of_the_screen(self):
        self.register()
        server = self.server("read")

        text = self.call(server, "project_context_prompt", project="web")

        self.assertIn("# Project Web: context", text)
        self.assertIn("### `demo`", text)
        self.assertIn("## Rules you must follow", text)

    def test_an_unknown_project_is_refused(self):
        self.register()
        server = self.server("read")

        self.assertIn(
            "no project",
            self.refused(server, "project_context_prompt", project="nope"),
        )


class InsightsToolsTest(RemoteToolsCase):
    def test_the_organization_and_one_project(self):
        from app.services.insights import clear_cache

        self.register()
        clear_cache()
        self.addCleanup(clear_cache)
        server = self.server("read")

        org = self.call(server, "insights", section="delivery", period=7)
        project = self.call(
            server, "insights", section="risk", project="web", per_page=5
        )

        self.assertEqual(
            (org["scope"], org["section"], org["period"]), ("org", "delivery", 7)
        )
        self.assertIn("dora", org["delivery"])
        self.assertEqual((project["scope"], project["project_id"]), ("project", "p1"))
        self.assertEqual(project["risk"]["vulnerabilities"]["per_page"], 5)
        self.assertIn("no project", self.refused(server, "insights", project="nope"))


class SecurityToolsTest(RemoteToolsCase):
    def test_read_the_project_then_scan_it(self):
        self.register()
        server = self.server()

        never = self.call(server, "project_security", project="web")

        self.assertIsNone(never["scanned_at"])
        self.assertEqual(never["items"], [])
        worker_waits(self, run=False)
        queued = self.call(server, "scan_project_security", project="web")
        self.assertEqual(queued["status"], "queued")
        self.assertNotIn("jobs", queued)
        self.assertTrue(self.call(server, "project_security", project="p1")["scanning"])

    def test_the_app_context_prompt_is_the_markdown_of_the_overview(self):
        registry_id = self.register()
        server = self.server("read")

        text = self.call(server, "app_context_prompt", id=registry_id)

        self.assertIn("# Work on demo", text)
        self.assertIn("## Where to start", text)
        self.assertIn("`apps_get`", text)

    def test_the_fix_prompt_is_the_markdown_of_the_tab(self):
        self.register()
        server = self.server("read")

        text = self.call(server, "security_fix_prompt", project="web", filter="prod")

        self.assertIn("## Rules you must follow", text)
        self.assertIn("Nothing to fix", text)

    def test_the_template_prompt_is_the_markdown_of_the_catalog(self):
        from app.services.templates import published, service as catalog
        from tests.test_template_prompt import INDEX

        self.delenv("ACTION_PLATFORM_TEMPLATES")
        fake = published.TemplatesIndex("https://example.com/index.json", ttl=600)
        fake.cached = INDEX
        fake.fetched_at = 10**12
        self.patch(catalog, "index", fake)
        server = self.server("read")

        text = self.call(
            server, "template_prompt", type="web", template="fastapi", stack="python"
        )

        self.assertIn("# Create an app from the fastapi template", text)
        self.assertIn("## First release and deploy", text)
        self.assertIn(
            "not found",
            self.refused(server, "template_prompt", type="web", template="nope"),
        )

    def test_open_the_fix_pull_request_queues_the_job(self):
        self.register()
        server = self.server()

        worker_waits(self, run=False)
        queued = self.call(server, "open_security_fix_pr", project="web", app="demo")

        self.assertEqual(queued["status"], "queued")
        self.assertNotIn("job_id", queued)
        self.assertIn(
            "no app",
            self.refused(server, "open_security_fix_pr", project="web", app="nope"),
        )

    def test_fix_with_ai_queues_in_ci_mode_without_a_sandbox(self):
        from app.repositories.ai import AiStore

        self.register()
        server = self.server()

        with self.app.state.db.session() as s:
            AiStore(s, self.app.state.sealer).save(
                self.org["id"], "t", True, "xai", "", 0, key="xai-test-key"
            )
            s.commit()

        queued = self.call(
            server, "fix_with_ai", project="web", app="demo", kind="security"
        )

        self.assertEqual(queued["mode"], "ci")
        self.assertIsNotNone(queued["job_id"])

        run = self.call(
            server, "ai_fix_run", project="web", app="demo", job_id=queued["job_id"]
        )

        self.assertEqual((run["mode"], run["status"]), ("ci", "queued"))
        self.assertEqual(run["max_attempts"], 3)

    def test_fix_with_ai_in_sandbox_mode_needs_a_ready_sandbox(self):
        from app.repositories.ai import AiStore
        from app.services.jobs.workers import Workers

        self.register()
        server = self.server()

        self.assertIn(
            "has not enabled AI",
            self.refused(
                server, "fix_with_ai", project="web", app="demo", kind="security"
            ),
        )

        with self.app.state.db.session() as s:
            AiStore(s, self.app.state.sealer).save(
                self.org["id"],
                "t",
                True,
                "xai",
                "",
                0,
                key="xai-test-key",
                mode="sandbox",
            )
            s.commit()

        self.assertIn(
            "Fix with AI cannot run now in sandbox mode: no live worker takes ai_fix jobs",
            self.refused(
                server, "fix_with_ai", project="web", app="demo", kind="security"
            ),
        )
        Workers(self.app.state.db).beat(
            "w1",
            ["ai_fix"],
            "host",
            sandbox=json.dumps({"status": "ready", "reason": "", "isolation": "test"}),
        )

        queued = self.call(
            server, "fix_with_ai", project="web", app="demo", kind="security"
        )

        self.assertIsNotNone(queued["job_id"])

    def test_a_read_only_token_cannot_open_the_fix_pull_request(self):
        self.register()
        server = self.server("read")

        self.assertIn(
            "app.flow",
            self.refused(server, "open_security_fix_pr", project="web", app="demo"),
        )

    def test_a_read_only_token_cannot_scan(self):
        self.register()
        server = self.server("read")

        self.assertIn(
            "app.sync", self.refused(server, "scan_project_security", project="web")
        )


class DeployFixPromptToolTest(AppToolsCase):
    def test_the_brief_of_one_deployment_with_a_read_token(self):
        from app.core.db.models import Deployment

        with self.app.state.db.session() as s:
            s.add(
                Deployment(
                    id="d1",
                    app_id="a1",
                    target="lambda",
                    kind="aws/lambda",
                    stage="prod",
                    version="1.2.3",
                    status="failure",
                    executor="platform",
                    external_ref="job-1",
                    error="AccessDenied",
                )
            )

        server = self.server("read")

        text = self.call(
            server, "deploy_fix_prompt", id=self.registry_id, deployment="d1"
        )

        self.assertIn("# Fix the failed deploy of demo v1.2.3 to prod", text)
        self.assertIn("AccessDenied", text)
        self.assertIn("## Next steps", text)
        self.assertIn(
            "not found",
            self.refused(
                server, "deploy_fix_prompt", id=self.registry_id, deployment="nope"
            ),
        )


class ConnectionToolsTest(RemoteToolsCase):
    def setUp(self):
        super().setUp()
        from unittest import mock

        from action_platform.plugins import registry
        from tests.test_connection_fix_prompt import Dokploy

        registry.reset()
        self.addCleanup(registry.reset)
        found = [registry.Loaded(Dokploy(), "apx-dokploy", "1.0.0")]
        patcher = mock.patch.object(
            registry.Plugins, "find", staticmethod(lambda known=None: found)
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_fix_prompt_is_the_brief_of_the_card_without_the_key(self):
        self.client.put(
            "/api/v1/plugins/dokploy/options",
            json={"options": {"url": "https://dok.test", "api_key": "sk-live-9"}},
            headers=self.h(),
        )
        self.client.post("/api/v1/connections/deploy/dokploy/check", headers=self.h())
        server = self.server("read")

        text = self.call(server, "connection_fix_prompt", plugin="dokploy")

        self.assertIn("# Fix the Dokploy connection", text)
        self.assertIn("Not authorized for this organization", text)
        self.assertNotIn("sk-live-9", text)
        self.assertIn(
            "404", self.refused(server, "connection_fix_prompt", plugin="nope")
        )

    def test_test_connection_runs_the_check_with_connect_manage(self):
        self.client.put(
            "/api/v1/plugins/dokploy/options",
            json={"options": {"url": "https://dok.test", "api_key": "sk-live-9"}},
            headers=self.h(),
        )

        result = self.call(self.server(), "test_connection", plugin="dokploy")

        self.assertEqual(result["plugin"], "dokploy")
        self.assertEqual(result["status"], "unauthorized")
        self.assertEqual(result["facts"]["url"], "https://dok.test")
        self.assertNotIn("sk-live-9", json.dumps(result))
        self.assertEqual(
            self.client.get(
                "/api/v1/connections/deploy/dokploy/check", headers=self.h()
            ).json()["status"],
            "unauthorized",
        )
        self.assertIn(
            "connect.manage",
            self.refused(self.server("read"), "test_connection", plugin="dokploy"),
        )
        self.assertIn(
            "404", self.refused(self.server(), "test_connection", plugin="nope")
        )


class RollbackToolTest(AppToolsCase):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore

        self.scopes("dev", "prod")
        ConfigStore(self.app.state.db).set(
            self.registry_id,
            {
                "project": {"name": "demo"},
                "deploy": {
                    "targets": [
                        {"name": "lambda", "kind": "aws/lambda", "stages": ["dev"]},
                        {"name": "site", "kind": "aws/lambda", "stages": ["dev"]},
                    ]
                },
            },
        )

    def test_a_rollback_dry_run_ships_the_named_target_alone(self):
        from unittest import mock

        from action_platform.core.context import DeployResult
        from action_platform.core.facade import ActionPlatform

        asked: list = []

        def deploy(
            tool,
            target=None,
            dry_run=False,
            stage=None,
            version=None,
            skip_gates=(),
            workload_env=None,
        ):
            asked.append((target, stage, dry_run, version))

            return [DeployResult(True, target, "1.2.3", stage=stage)]

        with mock.patch.object(ActionPlatform, "deploy", deploy):
            results = self.call(
                self.server(),
                "rollback",
                id=self.registry_id,
                target="site",
                stage="dev",
                version="1.2.3",
            )

        self.assertEqual(asked, [("site", "dev", True, "v1.2.3")])
        self.assertEqual([r["target"] for r in results], ["site"])

    def test_a_rollback_needs_app_release(self):
        self.assertIn(
            "app.release",
            self.refused(
                self.server("read,write"),
                "rollback",
                id=self.registry_id,
                target="site",
                stage="dev",
                version="1.2.3",
            ),
        )
