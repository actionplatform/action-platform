"""`action-platform pull-requests open` command."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console

from action_platform.core.wiring import wired

console = Console()


def run(
    base: str | None = typer.Option(
        None, "--base", help="Target branch (default from git-flow)"
    ),
    title: str | None = typer.Option(
        None, "--title", help="Default: first commit on the branch"
    ),
    body: str | None = typer.Option(
        None,
        "--body",
        help="Default: commits grouped by type; on an open pull request, replaces its description",
    ),
    draft: bool = typer.Option(False, "--draft"),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Show target, title and body; open nothing"
    ),
) -> None:
    """Open a pull request for the current branch: audits git-flow, pushes new commits, picks the target, describes the commits. Run again to push more commits to the pull request already open."""
    cwd = Path.cwd()

    if dry_run:
        proposal = wired.gitflow(cwd).propose(base=base, title=title)
        console.print(f"[bold]{proposal.head}[/bold] → [bold]{proposal.base}[/bold]")
        console.print(f"title: {proposal.title}\n")
        console.print(body or proposal.body)
        return

    ref = wired.gitflow(cwd).open_pr(base=base, title=title, body=body, draft=draft)

    if not ref.existing:
        console.print(f"[green]opened[/green] #{ref.number} {ref.url}")
        return

    state = "updated" if ref.updated else "already open"
    console.print(
        f"[green]{state}[/green] #{ref.number} {ref.url} — pushed {ref.pushed} commit(s)"
    )
