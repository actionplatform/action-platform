"""`action-platform-api slugs`."""

from __future__ import annotations

import typer

from app.cli.context import auth_service
from app.core.db.slug_audit import ambiguous_slugs

app = typer.Typer(
    help="Check the slugs the platform already holds.",
    no_args_is_help=True,
)


@app.command("check")
def check() -> None:
    """List organization slugs and app names with a double, leading or trailing hyphen; nothing is changed."""
    with auth_service() as auth:
        findings = ambiguous_slugs(auth.db)

    for finding in findings:
        typer.echo(f"{finding.kind}\t{finding.id}\t{finding.value}")

    typer.echo(f"{len(findings)} found", err=True)

    if findings:
        raise typer.Exit(1)
