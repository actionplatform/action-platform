"""`action-platform insights` — the management dashboard of the platform the CLI is logged in to; JSON on stdout."""

from __future__ import annotations

import typer

from action_platform.mcp.tools.remote.common import org_of, project_of
from action_platform.remote.client import Remote

SECTIONS = ("overview", "delivery", "risk")
PERIODS = (7, 30, 90)


def insights(
    section: str = typer.Argument("overview", help="overview, delivery or risk"),
    period: int = typer.Option(30, help="7, 30 or 90 days"),
    project: str | None = typer.Option(
        None, help="Project id or slug; omitted, the whole organization"
    ),
    page: int = typer.Option(1, help="Page of the section's table"),
) -> None:
    """Overview, delivery or risk over the projects you see, for the last 7, 30 or 90 days."""
    if section not in SECTIONS:
        raise typer.BadParameter(f"section is one of {', '.join(SECTIONS)}")

    if period not in PERIODS:
        raise typer.BadParameter("period is 7, 30 or 90")

    remote = Remote.from_credentials()

    if project is None:
        found = remote.insights(section, period, None, page)
    else:
        row = project_of(remote, project)
        found = remote.insights(section, period, row.id, page, 25, org_of(row))

    typer.echo(found.model_dump_json(indent=2, exclude_none=True))
