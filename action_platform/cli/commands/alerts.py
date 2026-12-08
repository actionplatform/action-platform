"""`action-platform alerts <verb>` — the alerts of an app in one scope, read by the platform."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli.observe import APP, LIMIT, SCOPE, read, when

console = Console()

app = typer.Typer(
    help="The alerts of an app in one scope, read by the platform.",
    no_args_is_help=True,
)


@app.command("list")
def listing(app_: str | None = APP, scope: str = SCOPE, limit: int = LIMIT) -> None:
    """The app's alerts in the scope: name, state, since when, why."""
    found = read(app_, "alerts", scope, 60, limit)

    for observation in found.observations:
        for alert in observation.items:
            console.print(
                f"[bold]{escape(str(alert.get('name', '')))}[/bold] {escape(str(alert.get('state', '')))} "
                f"[dim]{when(alert.get('updated_at'))}[/dim] {escape(str(alert.get('reason', '')))}"
            )
