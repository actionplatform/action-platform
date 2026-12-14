"""`action-platform branches issue` command: open an issue on the app's code host through the hosted platform."""

from __future__ import annotations

import typer
from rich.console import Console

from action_platform.cli.commands.agents import SESSION_ID, in_session
from action_platform.cli.commands.deploy import _remote_app

console = Console()


def run(
    title: str = typer.Argument(..., help="The issue's title"),
    body: str = typer.Option("", "--body", help="The issue's description"),
    label: list[str] = typer.Option(
        [], "--label", "-l", help="A label the repository has; repeat for more"
    ),
    app: str | None = typer.Option(
        None,
        "--app",
        help="App id or name on the platform; default: this repository's project name",
    ),
    session: str | None = SESSION_ID,
) -> None:
    """Open an issue on the app's GitHub or GitLab repository; its number is the code `action-platform branches start` takes."""
    remote, _, row = _remote_app(app)
    issue = remote.create_issue(
        row.registry_id, title, body, label, **in_session(session)
    )
    console.print(f"[green]opened[/green] #{issue.number} {issue.url}")
