from __future__ import annotations

import click
from typer.main import get_command

from action_platform.cli.apply import confirmed
from action_platform.cli.setup import app


HAS_ITS_OWN = {"merge"}
ASKS_INSTEAD = {"destroy", "deployments destroy", "plugin install"}


def commands(group: click.Group, path: str = ""):
    for name, command in group.commands.items():
        full = f"{path} {name}".strip()

        if isinstance(command, click.Group):
            yield from commands(command, full)
        else:
            yield full, command


def flags(command: click.Command) -> set[str]:
    return {opt for param in command.params for opt in getattr(param, "opts", [])}


def test_every_command_with_yes_takes_dry_run():
    missing = [
        name
        for name, command in commands(get_command(app))
        if "--yes" in flags(command)
        and "--dry-run" not in flags(command)
        and name not in HAS_ITS_OWN | ASKS_INSTEAD
    ]

    assert missing == []


def test_confirmed_passes_yes_through_and_refuses_both():
    assert confirmed(True, False) is True
    assert confirmed(False, True) is False
    assert confirmed(False, False) is False

    try:
        confirmed(True, True)
    except click.UsageError as e:
        assert "contradict" in e.message
    else:
        raise AssertionError("both flags were accepted")
