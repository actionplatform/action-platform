"""`action-platform scopes [list]` — where this repository's releases are deployed."""

from __future__ import annotations

import typer

from action_platform.cli.commands import deploy as deploy_cmd

app = typer.Typer(
    help="Where this repository's releases are deployed, from `[[scopes]]`; none means it does not deploy.",
    invoke_without_command=True,
)


@app.callback()
def main(ctx: typer.Context) -> None:
    """Where this repository's releases are deployed."""
    if ctx.invoked_subcommand is None:
        deploy_cmd.scopes()


app.command("list")(deploy_cmd.scopes)
