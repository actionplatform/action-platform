from __future__ import annotations

import pytest
from typer.testing import CliRunner

from action_platform.cli.setup import app

PANELS = {
    "Session": ["login", "logout", "whoami"],
    "Project": ["init", "install", "cloud", "service", "app"],
    "Git-flow": ["issue", "branch", "push", "pr", "merge", "gitflow"],
    "Release & deploy": ["release", "readiness", "deploy", "rollback", "destroy"],
    "Observe": ["deployments", "deploy-record", "diagnose", "logs", "scopes", "insights"],
    "Code host & CI": ["ci", "github", "protection"],
    "Organization": ["access", "connection"],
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


def lines_of(out: str) -> list[str]:
    return [line.strip().strip("│|").strip() for line in out.splitlines()]


def test_the_help_lists_the_panels_and_their_commands_in_flow_order():
    out = CliRunner().invoke(app, ["--help"], terminal_width=120).output
    lines = lines_of(out)
    at = 0

    for panel, names in PANELS.items():
        at = next(i for i in range(at, len(lines)) if f" {panel} " in f" {lines[i]} ")

        for name in names:
            at = next(
                i for i in range(at + 1, len(lines)) if lines[i].split(" ")[0] == name
            )


def test_the_git_hook_check_stays_out_of_the_help():
    assert "gitflow-check" not in CliRunner().invoke(app, ["--help"]).output
