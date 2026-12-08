"""`action-platform metrics delivery`: the dashboard windows, and `insights` as the old name."""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from action_platform.cli.setup import app
from action_platform.core.periods import days
from action_platform.remote import client
from action_platform.remote.schemas import Insights, ProjectRow

PROJECT = ProjectRow(
    id="p1",
    name="Shop",
    slug="shop",
    organization={"id": "o1", "name": "Acme"},
    apps=[{"id": "d1", "name": "orders", "registry_id": "r1"}],
)
GONE = "the old name goes away in the next minor release"


class Platform:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def projects(self, organization=None):
        return [PROJECT]

    def insights(
        self,
        section="overview",
        period=30,
        project=None,
        page=1,
        per_page=25,
        organization=None,
    ):
        self.calls.append((section, period, project, page, per_page, organization))

        return Insights(
            scope="org",
            section=section,
            period=period,
            start="2026-11-08T00:00:00Z",
            end="2026-12-08T00:00:00Z",
            previous_start="2026-10-09T00:00:00Z",
        )


@pytest.fixture
def platform(monkeypatch):
    found = Platform()
    monkeypatch.setattr(
        client.Remote, "from_credentials", classmethod(lambda cls: found)
    )

    return found


def invoke(*args):
    return CliRunner().invoke(app, list(args))


def test_delivery_reads_the_delivery_section_over_thirty_days(platform):
    result = invoke("metrics", "delivery")

    assert result.exit_code == 0
    assert platform.calls == [("delivery", 30, None, 1, 25, None)]
    assert json.loads(result.stdout)["section"] == "delivery"


@pytest.mark.parametrize("since,period", [("7d", 7), ("30d", 30), ("90d", 90)])
def test_since_maps_to_the_period(platform, since, period):
    result = invoke("metrics", "delivery", "--since", since)

    assert result.exit_code == 0
    assert platform.calls[0][1] == period
    assert json.loads(result.stdout)["period"] == period


def test_since_refuses_other_windows_with_the_allowed_list(platform):
    result = invoke("metrics", "delivery", "--since", "14d")

    assert result.exit_code != 0
    assert "7d, 30d, 90d" in str(result.output) + str(result.exception)
    assert platform.calls == []


def test_section_page_and_project_reach_the_platform(platform):
    result = invoke(
        "metrics",
        "delivery",
        "--section",
        "risk",
        "--since",
        "90d",
        "--project",
        "shop",
        "--page",
        "2",
    )

    assert result.exit_code == 0
    assert platform.calls == [("risk", 90, "p1", 2, 25, "o1")]


def test_an_unknown_section_is_refused(platform):
    result = invoke("metrics", "delivery", "--section", "cost")

    assert result.exit_code != 0
    assert "overview, delivery, risk" in str(result.output) + str(result.exception)
    assert platform.calls == []


def test_days_knows_the_three_windows():
    assert [days(w) for w in ("7d", "30d", "90d")] == [7, 30, 90]


def test_insights_stays_hidden_and_tells_the_new_name(platform):
    hidden = {
        (c.name or c.callback.__name__) for c in app.registered_commands if c.hidden
    }
    result = CliRunner().invoke(app, ["insights"])

    assert "insights" in hidden
    assert result.exit_code == 0
    assert "`insights` is now `metrics delivery`" in result.output
    assert GONE in result.output


def test_insights_keeps_its_old_arguments_and_default_section(platform):
    result = CliRunner().invoke(
        app, ["insights", "risk", "--period", "7", "--project", "shop"]
    )

    assert result.exit_code == 0
    assert platform.calls == [("risk", 7, "p1", 1, 25, "o1")]

    invoke("insights")

    assert platform.calls[-1][:2] == ("overview", 30)


def test_insights_still_refuses_a_period_it_does_not_know(platform):
    result = invoke("insights", "--period", "14")

    assert result.exit_code != 0
    assert platform.calls == []
