"""`action-platform host …` — the code host of the organization's apps, through the platform the CLI is logged in to; JSON on stdout."""

from __future__ import annotations

import typer

from action_platform.cli.commands import (
    github as settings_cmd,
    protection as protection_cmd,
)

app = typer.Typer(
    help="Code host: branch protection on an app's repository, and the settings of the organization's repositories.",
    no_args_is_help=True,
)
app.add_typer(protection_cmd.app, name="protection")
app.add_typer(settings_cmd.app, name="settings")
