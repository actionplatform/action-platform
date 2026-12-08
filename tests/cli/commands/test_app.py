from __future__ import annotations

import json

import typer
from typer.testing import CliRunner

from action_platform.cli.commands import app as app_cmd
from action_platform.remote import client
from action_platform.remote.client import RemoteError
from action_platform.remote.schemas import (
    AppDetail,
    AppsMoved,
    CiLink,
    CiRuns,
    ProjectRow,
)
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


def project(slug: str, apps: list[tuple[str, str, str]]) -> ProjectRow:
    return ProjectRow(
        id=f"p-{slug}",
        name=slug.title(),
        slug=slug,
        apps=[{"id": d, "registry_id": r, "name": n} for r, d, n in apps],
    )


class Platform:
    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.moved = True
        self.organizations: list[str | None] = []
        self.kinds = {"d1": "github_actions"}
        self.rows = [
            project("shop", [("a1", "d1", "orders"), ("a3", "d3", "api")]),
            project("ops", [("a2", "d2", "api")]),
        ]

    def projects(self, organization=None):
        self.organizations.append(organization)

        return self.rows

    def app_ci(self, project, app, organization=None):
        self.calls.append(("ci", app))

        if app == "d3":
            raise RemoteError(404, "no ci")

        if app == "d2":
            raise RemoteError(429, "slow down")

        return CiRuns(link=CiLink(kind=self.kinds.get(app, "none")), runs=[])

    def app(self, id):
        self.calls.append(("app", id))

        return AppDetail(id=id, url="u")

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


class AppListCommandTest(TempCase):
    def setUp(self):
        super().setUp()
        self.platform = Platform()
        self.patch(
            client.Remote, "from_credentials", classmethod(lambda cls: self.platform)
        )
        self.runner = CliRunner()
        self.app = typer.Typer()
        self.app.add_typer(app_cmd.app, name="app")

    def test_it_lists_id_name_and_project_without_asking_per_app(self):
        result = self.runner.invoke(self.app, ["app", "list", "--json"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(
            json.loads(result.output),
            [
                {"id": "a1", "name": "orders", "project": "Shop"},
                {"id": "a3", "name": "api", "project": "Shop"},
                {"id": "a2", "name": "api", "project": "Ops"},
            ],
        )
        self.assertEqual([c for c in self.platform.calls if c[0] == "ci"], [])

    def test_the_text_table_has_no_ci_column_by_default(self):
        result = self.runner.invoke(self.app, ["app", "list"])

        self.assertEqual(result.exit_code, 0, result.output)

        for text in ("ID", "NAME", "PROJECT", "orders", "Shop"):
            self.assertIn(text, result.output)

        self.assertNotIn("CI", result.output)

    def test_ci_adds_the_column_with_one_request_per_app(self):
        self.platform.rows = self.platform.rows[:1]

        result = self.runner.invoke(self.app, ["app", "list", "--ci", "--json"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(
            [r["ci"] for r in json.loads(result.output)], ["github_actions", "-"]
        )

    def test_ci_does_not_hide_a_failure_other_than_not_found(self):
        result = self.runner.invoke(self.app, ["app", "list", "--ci"])

        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("429", str(result.exception))

    def test_the_organization_narrows_the_listing(self):
        self.runner.invoke(self.app, ["app", "list", "--organization", "acme"])

        self.assertEqual(self.platform.organizations, ["acme"])


class AppByNameTest(TempCase):
    def setUp(self):
        super().setUp()
        self.platform = Platform()
        self.patch(
            client.Remote, "from_credentials", classmethod(lambda cls: self.platform)
        )
        self.runner = CliRunner()
        self.app = typer.Typer()
        self.app.add_typer(app_cmd.app, name="app")

    def test_move_takes_a_name(self):
        result = self.runner.invoke(self.app, ["app", "move", "orders", "ops"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(self.platform.calls[-1], (["a1"], "ops", False))

    def test_info_takes_a_name(self):
        self.runner.invoke(self.app, ["app", "info", "orders"])

        self.assertEqual(self.platform.calls[-1], ("app", "a1"))

    def test_an_ambiguous_name_lists_the_candidates(self):
        result = self.runner.invoke(self.app, ["app", "move", "api", "ops"])

        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("a3 (Shop)", str(result.exception))
        self.assertIn("a2 (Ops)", str(result.exception))
        self.assertNotIn("move", [c[0] for c in self.platform.calls if len(c) == 3])

    def test_an_unknown_name_is_refused(self):
        result = self.runner.invoke(self.app, ["app", "remove", "nope"])

        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("app list", str(result.exception))
