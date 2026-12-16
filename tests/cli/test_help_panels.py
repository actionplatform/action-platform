from __future__ import annotations

import click
import pytest
from typer.main import get_command
from typer.testing import CliRunner

from action_platform.cli.setup import app

PANELS = {
    "Session": ["login", "logout", "whoami"],
    "Project": ["init", "install", "cloud", "services", "apps"],
    "Live": ["live"],
    "Git-flow": ["branches", "pull-requests", "gitflow"],
    "Release & deploy": ["releases"],
    "Observe": [
        "deployments",
        "diagnose",
        "scopes",
        "metrics",
        "logs",
        "traces",
        "alerts",
    ],
    "Code host & CI": ["pipelines", "host"],
    "Organization": ["access"],
    "Extend": ["plugin", "mcp"],
}


def placed() -> dict[str, str]:
    found = {
        (c.name or c.callback.__name__): c.rich_help_panel
        for c in app.registered_commands
    }
    found.update({g.name: g.rich_help_panel for g in app.registered_groups})

    return found


@pytest.mark.parametrize(
    "panel,names", sorted(PANELS.items(), key=lambda item: item[0])
)
def test_every_command_sits_in_its_panel(panel, names):
    found = placed()

    assert {name: found[name] for name in names} == {name: panel for name in names}


def test_the_commands_are_listed_panel_by_panel_in_flow_order():
    group = get_command(app)
    listed = group.list_commands(click.Context(group))
    wanted = [name for names in PANELS.values() for name in names]

    assert [name for name in listed if name in wanted] == wanted


def test_the_old_deploy_commands_stay_out_of_the_help():
    listed = CliRunner().invoke(app, ["--help"]).output

    for old in ("deploy", "rollback", "destroy", "release", "readiness"):
        assert f"│ {old} " not in listed


def test_the_deprecated_commands_are_hidden_not_removed():
    hidden = {
        (c.name or c.callback.__name__) for c in app.registered_commands if c.hidden
    } | {g.name for g in app.registered_groups if g.hidden}

    assert {
        "ci",
        "release",
        "deploy",
        "github",
        "protection",
        "jobs",
        "connection",
        "admin",
        "insights",
        "app",
        "service",
        "issue",
        "branch",
        "push",
        "pr",
        "merge",
    } <= hidden
    assert {"pipelines", "metrics"}.isdisjoint(hidden)


def test_the_git_hook_check_stays_out_of_the_help():
    assert "gitflow-check" not in CliRunner().invoke(app, ["--help"]).output
