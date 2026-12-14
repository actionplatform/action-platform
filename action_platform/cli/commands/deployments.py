"""`action-platform deployments <verb>` — ship, follow and undo what arrives at the app's targets."""

from __future__ import annotations

import time

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli import alias
from action_platform.cli.commands import deploy as deploy_cmd
from action_platform.core.operations import Status, shown, status_of
from action_platform.remote import deployments as found
from action_platform.remote.schemas import DeploymentRow

console = Console()

app = typer.Typer(
    help="Deployments on the platform: ship a release, follow it, roll it back, and record one made outside it.",
    invoke_without_command=True,
)

ID = typer.Argument(
    None, help="A deployment id from `deployments list`; default: the app's latest"
)
WAIT_SECONDS = 900.0


@app.callback()
def main(
    ctx: typer.Context,
    app_: str | None = deploy_cmd.APP,
    sync: bool = deploy_cmd.SYNC,
    limit: int = deploy_cmd.LIMIT,
    stage: str | None = deploy_cmd.SCOPE_FILTER,
    target: str | None = deploy_cmd.TARGET_FILTER,
) -> None:
    """What arrived at each of the app's targets on the platform, whoever shipped it."""
    if ctx.invoked_subcommand is None:
        deploy_cmd.deployments(app_, sync, limit, stage, target)


def _row(app_: str | None, deployment: str | None) -> DeploymentRow:
    remote, project, row = deploy_cmd._remote_app(app_)

    return found.find(remote, project.id, row.id, deployment)


def get(
    deployment: str | None = ID,
    app_: str | None = deploy_cmd.APP,
) -> None:
    """One deployment of the app: target, scope, release, status, who shipped it and where it can be seen."""
    row = _row(app_, deployment)
    typer.echo(row.model_dump_json(indent=2))


def status(
    deployment: str | None = ID,
    app_: str | None = deploy_cmd.APP,
) -> None:
    """Where a deployment stands: queued, running, succeeded, failed or canceled."""
    row = _row(app_, deployment)
    scope = f" {row.stage}" if row.stage else ""
    console.print(
        f"{escape(shown(row.status))}  {escape(row.target)} {escape(row.version)}{escape(scope)}"
    )

    if row.error:
        console.print(f"  {escape(row.error)}")


def logs(
    deployment: str | None = ID,
    app_: str | None = deploy_cmd.APP,
    follow: bool = typer.Option(
        False, "--follow", "-f", help="Keep printing until the deployment finishes"
    ),
) -> None:
    """What the platform wrote while it ran the deployment."""
    remote, project, row = deploy_cmd._remote_app(app_)
    current = found.find(remote, project.id, row.id, deployment)
    after = 0

    while True:
        page = found.logs(remote, current, after)

        for line in page.lines:
            console.print(line.line, highlight=False, markup=False)

        after = page.next

        if page.finished or not follow:
            if follow or page.finished:
                console.print(f"[dim]deployment {escape(shown(page.status))}[/dim]")

            return

        time.sleep(1.5)


def wait(
    deployment: str | None = ID,
    app_: str | None = deploy_cmd.APP,
    timeout: float = typer.Option(
        WAIT_SECONDS, "--timeout", help="Seconds to wait before giving up"
    ),
) -> None:
    """Wait until the deployment finishes; exit 1 when it failed or was canceled, or is still running after --timeout."""
    remote, project, row = deploy_cmd._remote_app(app_)
    current = found.wait(remote, project.id, row.id, deployment, timeout)
    outcome = found.summary(current)
    console.print(
        f"{escape(outcome.status)}  {escape(current.target)} {escape(current.version)}"
    )

    if current.error:
        console.print(f"  {escape(current.error)}")

    if not outcome.finished or status_of(current.status) in (
        Status.FAILED,
        Status.CANCELED,
    ):
        raise typer.Exit(1)


app.command("create")(deploy_cmd.create)
app.command("list")(deploy_cmd.deployments)
app.command("get")(get)
app.command("status")(status)
app.command("logs")(logs)
app.command("wait")(wait)
app.command("rollback")(deploy_cmd.rollback_to)
app.command("destroy")(deploy_cmd.destroy)
app.command("record")(deploy_cmd.record)
app.command("readiness")(deploy_cmd.readiness)
app.command("migrate")(deploy_cmd.migrate_name)
app.command("migrate-name", hidden=True)(
    alias.command(
        "deployments migrate-name", "deployments migrate", deploy_cmd.migrate_name
    )
)
