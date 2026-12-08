"""`action-platform metrics <verb>` — figures of the platform the CLI is logged in to; JSON on stdout."""

from __future__ import annotations

import typer

from action_platform.core.exception import ActionPlatformError
from action_platform.core.periods import WINDOWS, days
from action_platform.mcp.tools.remote.common import org_of, project_of
from action_platform.remote.client import Remote

SECTIONS = ("overview", "delivery", "risk")

app = typer.Typer(
    help="Figures of the platform you are logged in to: delivery metrics over the projects you see.",
    no_args_is_help=True,
)


@app.command()
def delivery(
    section: str = typer.Option(
        "delivery", "--section", help=f"One of: {', '.join(SECTIONS)}"
    ),
    since: str = typer.Option(
        "30d",
        "--since",
        help=f"One of: {', '.join(WINDOWS)}; compared with the same span before",
    ),
    project: str | None = typer.Option(
        None, help="Project id or slug; omitted, the whole organization"
    ),
    page: int = typer.Option(1, help="Page of the section's table"),
) -> None:
    """Delivery metrics (DORA, lead time, release cadence, CI health) over the projects you see; --section overview or risk reads the other tabs."""
    if section not in SECTIONS:
        raise ActionPlatformError(
            f"section {section!r} is not one of: {', '.join(SECTIONS)}"
        )

    period = days(since)
    remote = Remote.from_credentials()

    if project is None:
        found = remote.insights(section, period, None, page)
    else:
        row = project_of(remote, project)
        found = remote.insights(section, period, row.id, page, 25, org_of(row))

    typer.echo(found.model_dump_json(indent=2, exclude_none=True))
