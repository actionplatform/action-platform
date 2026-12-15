from __future__ import annotations

import typer
from typer.testing import CliRunner

from action_platform.cli.commands import teams as teams_cmd
from action_platform.remote import client
from action_platform.remote.schemas import Created, Ok, TeamRow
from tests.support import TempCase


class Platform:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def teams(self, organization=None):
        return [
            TeamRow(
                id="t1",
                name="Core",
                slug="core",
                description="Old",
                members=[{"user_id": "u1"}],
                projects=[{"id": "p1", "name": "Shop", "slug": "shop"}],
            )
        ]

    def create_team(self, name, description="", organization=None):
        self.calls.append(("create_team", name, description))

        return Created(id="t2", name=name)

    def update_team(self, team_id, name, description="", organization=None):
        self.calls.append(("update_team", team_id, name, description))

        return Created(id=team_id, name=name)

    def delete_team(self, team_id, organization=None):
        self.calls.append(("delete_team", team_id))

    def add_team_member(self, team_id, user_id, role="developer", organization=None):
        self.calls.append(("add_team_member", team_id, user_id, role))

        return Ok()

    def set_team_member_role(self, team_id, user_id, role, organization=None):
        self.calls.append(("set_team_member_role", team_id, user_id, role))

        return Ok()

    def remove_team_member(self, team_id, user_id, organization=None):
        self.calls.append(("remove_team_member", team_id, user_id))


class TeamsCommandTest(TempCase):
    def setUp(self):
        super().setUp()
        self.platform = Platform()
        self.patch(
            client.Remote, "from_credentials", classmethod(lambda cls: self.platform)
        )
        self.runner = CliRunner()
        self.app = typer.Typer()
        self.app.add_typer(teams_cmd.app, name="teams")

    def run_cli(self, *args: str):
        result = self.runner.invoke(self.app, ["teams", *args])
        self.assertEqual(result.exit_code, 0, result.output)

        return result

    def test_list_shows_members_and_projects(self):
        result = self.run_cli("list")

        self.assertIn("Core (t1): 1 members; projects: Shop", result.output)

    def test_create_sends_the_description(self):
        self.run_cli("create", "Ops", "--description", "Run")

        self.assertEqual(self.platform.calls, [("create_team", "Ops", "Run")])

    def test_update_keeps_what_is_left_out(self):
        self.run_cli("update", "core", "--name", "Platform")

        self.assertEqual(
            self.platform.calls, [("update_team", "t1", "Platform", "Old")]
        )

    def test_delete_finds_the_team_by_name(self):
        result = self.run_cli("delete", "Core")

        self.assertIn("Core deleted", result.output)
        self.assertEqual(self.platform.calls, [("delete_team", "t1")])

    def test_a_member_is_added_changed_and_removed(self):
        self.run_cli("members", "add", "core", "u1", "--role", "maintainer")
        self.run_cli("members", "update", "core", "u1", "--role", "viewer")
        self.run_cli("members", "remove", "core", "u1")

        self.assertEqual(
            self.platform.calls,
            [
                ("add_team_member", "t1", "u1", "maintainer"),
                ("set_team_member_role", "t1", "u1", "viewer"),
                ("remove_team_member", "t1", "u1"),
            ],
        )

    def test_an_unknown_team_is_refused(self):
        result = self.runner.invoke(self.app, ["teams", "delete", "nope"])

        self.assertNotEqual(result.exit_code, 0)
        self.assertEqual(self.platform.calls, [])
