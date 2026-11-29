from __future__ import annotations

import json

import typer
from typer.testing import CliRunner

from action_platform.cli.commands import insights
from action_platform.remote import client
from action_platform.remote.schemas import Insights
from tests.support import TempCase


class Project:
    id = "p1"
    slug = "shop"
    organization = None
    apps = []


class Platform:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def projects(self, organization=None):
        return [Project()]

    def insights(self, section, period, project, page, per_page=25, organization=None):
        self.calls.append((section, period, project, page))

        return Insights(
            scope="project" if project else "org",
            project_id=project,
            section=section,
            period=period,
            start="2026-11-20T00:00:00Z",
            end="2026-11-27T00:00:00Z",
            previous_start="2026-11-13T00:00:00Z",
            delivery={"stages": {}},
        )


class InsightsCommandTest(TempCase):
    def setUp(self):
        super().setUp()
        self.platform = Platform()
        self.patch(
            client.Remote, "from_credentials", classmethod(lambda cls: self.platform)
        )
        self.app = typer.Typer()
        self.app.command()(insights.insights)
        self.runner = CliRunner()

    def test_the_organization_by_default(self):
        result = self.runner.invoke(self.app, [])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(json.loads(result.output)["scope"], "org")
        self.assertEqual(self.platform.calls, [("overview", 30, None, 1)])

    def test_one_project_section_and_period(self):
        result = self.runner.invoke(
            self.app, ["delivery", "--period", "90", "--project", "shop"]
        )

        self.assertEqual(json.loads(result.output)["project_id"], "p1")
        self.assertEqual(self.platform.calls, [("delivery", 90, "p1", 1)])

    def test_a_wrong_section_or_period_is_refused(self):
        self.assertNotEqual(self.runner.invoke(self.app, ["people"]).exit_code, 0)
        self.assertNotEqual(
            self.runner.invoke(self.app, ["risk", "--period", "14"]).exit_code, 0
        )
        self.assertEqual(self.platform.calls, [])
