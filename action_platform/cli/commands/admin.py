"""`action-platform admin …` — platform internals kept for debugging: jobs and connections."""

from __future__ import annotations

import typer

from action_platform.cli.commands import connection as connection_cmd, jobs as jobs_cmd

app = typer.Typer(
    help="Platform internals: jobs and connections.",
    no_args_is_help=True,
)
app.add_typer(jobs_cmd.app, name="jobs")
app.add_typer(connection_cmd.app, name="connection")
