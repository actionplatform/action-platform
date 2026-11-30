"""`action-platform deployments [list | record | migrate-name]` — what arrived at the app's targets on the hosted platform."""

from __future__ import annotations

import typer

from action_platform.cli.commands import deploy as deploy_cmd

app = typer.Typer(
    help="Deployments on the platform: what arrived at each target, and recording one made outside it.",
    invoke_without_command=True,
)


@app.callback()
def main(
    ctx: typer.Context,
    app_: str | None = deploy_cmd.APP,
    sync: bool = deploy_cmd.SYNC,
) -> None:
    """What arrived at each of the app's targets on the platform, whoever shipped it."""
    if ctx.invoked_subcommand is None:
        deploy_cmd.deployments(app_, sync)


app.command("list")(deploy_cmd.deployments)
app.command("record")(deploy_cmd.record)
app.command("migrate-name")(deploy_cmd.migrate_name)
