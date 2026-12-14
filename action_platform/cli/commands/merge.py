"""`action-platform pull-requests merge` command: merge a pull request through the hosted platform, with the role, scope and job a release has."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli.commands.agents import SESSION_ID, in_session
from action_platform.cli.commands.deploy import _remote_app
from action_platform.core.exception import ActionPlatformError
from action_platform.remote.schemas import ApprovalHeld, JobQueued, MergePreview

console = Console()


def run(
    number: int = typer.Argument(..., help="The pull request number"),
    app: str | None = typer.Option(
        None,
        "--app",
        help="App id or name on the platform; default: this repository's project name",
    ),
    dry_run: bool = typer.Option(
        True,
        "--dry-run/--merge",
        help="Check the gates and name the method (default); --merge merges",
    ),
    yes: bool = typer.Option(
        False,
        "--yes",
        "-y",
        help="Check the gates and merge in the same call when all of them pass; a blocked pull request is not merged",
    ),
    session: str | None = SESSION_ID,
) -> None:
    """Merge a pull request once CI is green, the reviews are in, it is not a draft and git-flow passes; the method comes from the git-flow rules."""
    remote, _, row = _remote_app(app)
    answer = remote.merge_pr(
        row.registry_id, number, dry_run or yes, **in_session(session)
    )

    if yes and isinstance(answer, MergePreview) and answer.ok:
        answer = remote.merge_pr(row.registry_id, number, False, **in_session(session))

    _report(number, answer)


def _report(number: int, answer: MergePreview | JobQueued | ApprovalHeld) -> None:
    if isinstance(answer, ApprovalHeld) or (
        isinstance(answer, JobQueued) and answer.approval
    ):
        console.print(f"#{number}: {escape(answer.message or answer.approval or '')}")
        return

    if isinstance(answer, JobQueued):
        console.print(
            f"merge of #{number} is {answer.status}: action-platform admin jobs logs {answer.job} --follow"
        )
        return

    console.print(
        f"[bold]#{answer.number}[/bold] {escape(answer.head)} → {escape(answer.base)} "
        f"by {answer.method} at {answer.sha[:12]}"
    )

    for problem in answer.problems:
        console.print(f"  [red]✗[/red] {escape(problem)}")

    for note in answer.notes:
        console.print(f"  [dim]{escape(note)}[/dim]")

    if answer.merged:
        console.print(f"[green]merged[/green] {answer.merge_sha or ''}")
    elif answer.ok:
        console.print("[green]mergeable[/green]: run again with --merge")
    else:
        raise ActionPlatformError(f"#{number} cannot be merged")
