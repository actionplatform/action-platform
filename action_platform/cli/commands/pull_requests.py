"""`action-platform pull-requests <verb>` — open a pull request and merge it."""

from __future__ import annotations

import typer

from action_platform.cli.commands import merge as merge_cmd, pr as pr_cmd

app = typer.Typer(
    help="Pull requests of the app: open one for the current branch, merge it once the gates pass.",
    no_args_is_help=True,
)

app.command("open")(pr_cmd.run)
app.command("merge")(merge_cmd.run)
