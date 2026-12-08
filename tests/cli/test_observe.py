"""`action-platform logs`, `traces` and `alerts`: one read of the app in a scope, and the honest answer when nothing reads it."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from action_platform.cli.commands import logs as logs_cmd
from action_platform.cli.setup import app
from action_platform.remote import client
from action_platform.remote.schemas import ObserveView, ProjectRow

PROJECT = ProjectRow(
    id="p1",
    name="Shop",
    slug="shop",
    organization={"id": "o1", "name": "Acme"},
    apps=[{"id": "d1", "name": "orders", "registry_id": "r1"}],
)
NO_SOURCE = "no observability source for this app"


def view(signal: str, items: list[dict], available: bool = True) -> ObserveView:
    return ObserveView(
        signal=signal,
        scope="prod",
        available=available,
        detail=None if available else NO_SOURCE,
        observations=(
            [{"target": "api", "scope": "prod", "items": items}] if available else []
        ),
        limits={"since_minutes": 60, "limit": 100},
    )


class Platform:
    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.answers: dict[str, list[ObserveView]] = {}

    def projects(self, organization=None):
        return [PROJECT]

    def observe(self, project, app, signal, scope, since, limit, filter, after, org):
        self.calls.append(
            (project, app, signal, scope, since, limit, filter, after, org)
        )
        queued = self.answers[signal]

        return queued.pop(0) if len(queued) > 1 else queued[0]


@pytest.fixture
def platform(monkeypatch):
    found = Platform()
    monkeypatch.setattr(
        client.Remote, "from_credentials", classmethod(lambda cls: found)
    )

    return found


def invoke(*args):
    return CliRunner().invoke(app, list(args))


def test_logs_query_prints_the_lines_of_the_app_in_the_scope(platform):
    platform.answers["logs"] = [view("logs", [{"timestamp": 0, "message": "booted"}])]

    result = invoke(
        "logs", "query", "--app", "orders", "--scope", "prod", "--filter", "boot"
    )

    assert result.exit_code == 0, result.output
    assert "booted" in result.output
    assert platform.calls == [("p1", "d1", "logs", "prod", 60, 100, "boot", None, "o1")]


def test_nothing_reading_the_app_is_said_plainly(platform):
    platform.answers["traces"] = [view("traces", [], available=False)]

    result = invoke("traces", "list", "--app", "orders", "--scope", "prod")

    assert result.exit_code != 0
    assert str(result.exception) == NO_SOURCE


def test_alerts_list_prints_name_and_state(platform):
    platform.answers["alerts"] = [
        view("alerts", [{"name": "errors", "state": "ALARM", "reason": "5 > 1"}])
    ]

    result = invoke("alerts", "list", "--app", "orders", "--scope", "prod")

    assert result.exit_code == 0, result.output
    assert "errors" in result.output and "ALARM" in result.output


def test_the_window_beyond_a_day_is_refused(platform):
    result = invoke(
        "logs", "query", "--app", "orders", "--scope", "prod", "--since", "5000"
    )

    assert result.exit_code != 0
    assert platform.calls == []


def test_tail_follows_from_the_newest_line_and_stops_at_its_deadline(
    platform, monkeypatch
):
    clock = iter([0.0, 0.0, 10.0])
    monkeypatch.setattr(logs_cmd.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(logs_cmd.time, "sleep", lambda seconds: None)
    platform.answers["logs"] = [
        view("logs", [{"timestamp": 1000, "message": "first"}]),
        view("logs", [{"timestamp": 2000, "message": "second"}]),
    ]

    result = invoke(
        "logs", "tail", "--app", "orders", "--scope", "prod", "--seconds", "5"
    )

    assert result.exit_code == 0, result.output
    assert "first" in result.output and "second" in result.output
    assert [c[7] for c in platform.calls] == [None, 1000]
    assert [c[4] for c in platform.calls] == [15, 15]
