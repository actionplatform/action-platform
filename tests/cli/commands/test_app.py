from __future__ import annotations

import typer
from typer.testing import CliRunner

from action_platform.cli.commands import app as app_cmd
from action_platform.remote import client
from action_platform.remote.schemas import AppsMoved
from tests.support import TempCase


def answer(dry_run: bool, moved: bool = True) -> AppsMoved:
    ops = {"id": "p2", "name": "Ops", "slug": "ops"}

    return AppsMoved(
        dry_run=dry_run,
        project=ops,
        apps=[
            {
                "id": "d1",
                "registry_id": "a1",
                "name": "orders",
                "from_project": {"id": "p1", "name": "Shop", "slug": "shop"}
                if moved
                else ops,
                "to_project": ops,
                "moved": moved,
            }
        ],
    )


class Platform:
    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.moved = True

    def move_apps(self, apps, project, dry_run=True, organization=None):
        self.calls.append((apps, project, dry_run))

        return answer(dry_run, self.moved)


class AppMoveCommandTest(TempCase):
    def setUp(self):
        super().setUp()
        self.platform = Platform()
        self.patch(
            client.Remote, "from_credentials", classmethod(lambda cls: self.platform)
        )
        self.runner = CliRunner()
        self.app = typer.Typer()
        self.app.add_typer(app_cmd.app, name="app")

    def test_it_moves_the_app(self):
        result = self.runner.invoke(self.app, ["app", "move", "a1", "ops"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("orders moved: Shop → Ops", result.output)
        self.assertEqual(self.platform.calls, [(["a1"], "ops", False)])

    def test_a_dry_run_moves_nothing(self):
        result = self.runner.invoke(self.app, ["app", "move", "a1", "ops", "--dry-run"])

        self.assertIn("orders would move: Shop → Ops", result.output)
        self.assertEqual(self.platform.calls, [(["a1"], "ops", True)])

    def test_an_app_already_there_says_so(self):
        self.platform.moved = False

        result = self.runner.invoke(self.app, ["app", "move", "a1", "ops"])

        self.assertIn("orders is already in Ops", result.output)

    def test_the_project_is_required(self):
        self.assertNotEqual(
            self.runner.invoke(self.app, ["app", "move", "a1"]).exit_code, 0
        )
        self.assertEqual(self.platform.calls, [])
