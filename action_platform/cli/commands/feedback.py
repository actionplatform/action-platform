"""`action-platform feedback` command: report a problem or an idea about Action Platform itself, from this machine."""

from __future__ import annotations

import sys
import webbrowser

import typer
from rich.console import Console

from action_platform.core.exception import ActionPlatformError
from action_platform.core.feedback import KINDS, Report, send

console = Console()


def run(
    kind: str = typer.Argument(
        ...,
        help="bug (a platform tool failed), friction (confusing or slow) or idea (something missing)",
    ),
    title: str = typer.Argument(
        ..., help="One line naming the problem, 5 to 120 characters"
    ),
    what_happened: str = typer.Option(
        ..., "--what-happened", help="What the tool or flow did, with the error it gave"
    ),
    expected: str = typer.Option("", "--expected", help="What should have happened"),
    steps: str = typer.Option(
        "", "--steps", help="The calls that lead to it, in order"
    ),
    tool: str = typer.Option(
        "", "--tool", help="The tool involved, such as releases_create"
    ),
) -> None:
    """Report a bug, friction or idea about Action Platform itself; about the platform only, never your own project."""
    if kind not in KINDS:
        raise typer.BadParameter(f"kind is one of {', '.join(KINDS)}")

    try:
        sent = send(Report(kind, title, what_happened, expected, tool, steps))
    except ActionPlatformError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1) from e

    if sent.filed:
        label = "already open" if sent.duplicate else "filed"
        console.print(f"[green]{label}[/green] #{sent.number} {sent.url}")
        return

    console.print(f"{sent.message}:")
    typer.echo(sent.url)

    if sys.stdin.isatty() and sys.stdout.isatty():
        webbrowser.open(sent.url)
