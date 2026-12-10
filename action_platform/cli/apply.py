"""The two options of a command that does nothing unless told to: `--yes` does it, `--dry-run` says out loud what the default already is."""

from __future__ import annotations

import click
import typer

YES = typer.Option(
    False,
    "--yes",
    "-y",
    help="Do it; without it, only a dry run shows what would happen",
)
DRY_RUN = typer.Option(
    False,
    "--dry-run",
    help="Only show what would happen, which is what happens without --yes; not with --yes",
)


def confirmed(yes: bool, dry_run: bool) -> bool:
    """`yes`, once `--dry-run` is known not to contradict it."""
    if yes and dry_run:
        raise click.UsageError(
            "--dry-run and --yes contradict each other: --dry-run only shows what would happen, --yes does it; give one"
        )

    return yes
