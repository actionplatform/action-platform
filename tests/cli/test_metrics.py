"""`action-platform metrics delivery`: the dashboard windows, and `insights` as the old name."""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from action_platform.cli.setup import app
from action_platform.core.periods import days
from action_platform.remote import client
from action_platform.remote.schemas import Insights, MetricsView, ProjectRow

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

    def metrics(self, project, app, scope, metric, since=None, organization=None):
        self.calls.append((project, app, scope, metric, since, organization))

        return self.view

    view = MetricsView(
        scope="prod",
        metric="cpu",
        available=True,
        series=[
            {
                "target": "api",
                "name": "cpu",
                "unit": "percent",
                "points": [{"timestamp": 9, "value": 12.5}],
            }
        ],
        limits={"since_minutes": 60, "limit": 100},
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
    assert platform.calls == [("delivery", 30, None, 1, 25, "o1")]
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


def test_delivery_without_a_project_names_the_only_organization_it_can_read(platform):
    invoke("metrics", "delivery")

    assert platform.calls[0][5] == "o1"


def test_delivery_organization_flag_wins(platform):
    invoke("metrics", "delivery", "--organization", "o9")

    assert platform.calls[0][5] == "o9"


def test_delivery_leaves_the_organization_out_when_the_token_spans_several(platform):
    other = ProjectRow(
        id="p2", name="Blog", slug="blog", organization={"id": "o2", "name": "Other"}
    )
    platform.projects = lambda organization=None: [PROJECT, other]

    invoke("metrics", "delivery")

    assert platform.calls[0][5] is None


def test_delivery_leaves_the_organization_out_for_a_single_organization_token(platform):
    solo = ProjectRow(id="p3", name="Solo", slug="solo")
    platform.projects = lambda organization=None: [solo]

    invoke("metrics", "delivery")

    assert platform.calls[0][5] is None


def test_insights_without_a_project_also_names_the_organization(platform):
    invoke("insights")

    assert platform.calls[0][5] == "o1"


def test_insights_organization_flag_wins(platform):
    invoke("insights", "--organization", "o9")

    assert platform.calls[0][5] == "o9"


def query(*extra):
    return invoke(
        "metrics", "query", "cpu", "--app", "orders", "--scope", "prod", *extra
    )


def test_query_prints_the_series_of_the_app(platform):
    result = query("--since", "24h")

    assert result.exit_code == 0
    assert platform.calls == [("p1", "d1", "prod", "cpu", 1440, "o1")]
    assert json.loads(result.stdout)["series"][0]["points"] == [
        {"timestamp": 9, "value": 12.5}
    ]


@pytest.mark.parametrize(
    "since,minutes", [("90", 90), ("90m", 90), ("2h", 120), ("1d", 1440)]
)
def test_query_since_reads_minutes_hours_and_days(platform, since, minutes):
    query("--since", since)

    assert platform.calls[0][4] == minutes


@pytest.mark.parametrize("since", ["2d", "0", "soon", "-1h"])
def test_query_since_beyond_a_day_or_unreadable_is_refused(platform, since):
    result = query("--since", since)

    assert result.exit_code != 0
    assert platform.calls == []


def test_query_of_an_app_nothing_reads_says_so(platform):
    platform.view = platform.view.model_copy(
        update={
            "available": False,
            "detail": "no observability source for this app",
            "series": [],
        }
    )

    result = query()

    assert result.exit_code != 0
    assert "no observability source for this app" in str(result.output) + str(
        result.exception
    )


def test_query_needs_a_scope(platform):
    result = invoke("metrics", "query", "cpu", "--app", "orders")

    assert result.exit_code != 0
    assert platform.calls == []
