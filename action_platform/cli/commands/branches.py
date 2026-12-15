"""`action-platform branches <verb>` — start, push and audit the branches of the app, and open its issues."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli.apply import DRY_RUN, confirmed
from action_platform.cli.commands import (
    branch as branch_cmd,
    deploy as deploy_cmd,
    gitflow as gitflow_cmd,
    issue as issue_cmd,
    push as push_cmd,
)
from action_platform.mcp.tools.remote.common import org_of, organization_for
from action_platform.remote.client import Remote

console = Console()

app = typer.Typer(
    help="Branches of the app: start one from an issue, push it, audit it against git-flow, print the rules.",
    no_args_is_help=True,
)


def prune(
    yes: bool = deploy_cmd.YES,
    dry_run: bool = DRY_RUN,
    app_: str | None = deploy_cmd.APP,
    all_apps: bool = typer.Option(
        False, "--all", help="Every app of the organization instead of one"
    ),
    include_closed: bool = typer.Option(
        False,
        "--include-closed",
        help="Also the branches of closed unmerged pull requests whose tip is the pull request head, listed first",
    ),
    older_than: int | None = typer.Option(
        None,
        "--older-than",
        min=0,
        help="With --include-closed, only closed branches whose last commit is at least this many days old",
    ),
) -> None:
    """Delete the branches a merged pull request left behind: its tip is the pull request head, or only platform bump commits. Never the default, a protected or an open-pull-request branch. A dry run unless --yes: it lists each branch with why (needs app.flow)."""
    yes = confirmed(yes, dry_run)
    if all_apps:
        remote = Remote.from_credentials()
        answer = remote.prune_branches(
            None,
            None,
            not yes,
            include_closed,
            older_than,
            organization_for(remote),
        )
    else:
        remote, project, row = deploy_cmd._remote_app(app_)
        answer = remote.prune_branches(
            project.id,
            row.id,
            not yes,
            include_closed,
            older_than,
            org_of(project),
        )

    for found in answer.apps:
        console.print(f"[bold]{escape(found.app)}[/bold]")

        if found.error:
            console.print(f"  {escape(found.error)}")

        gone = set(found.deleted)

        for item in found.branches:
            mark = "deleted" if item.branch in gone else "would delete"
            console.print(
                f"  {mark} {escape(item.branch)}  {escape(item.kind)}  {escape(item.reason)}"
            )

        for branch, why in found.failed.items():
            console.print(f"  failed {escape(branch)}: {escape(why)}")

    verb = "deleted" if yes else "would delete"
    console.print(f"{verb} {answer.total} branch(es)")

    if not yes:
        console.print("dry run: run again with --yes to delete them")


app.command("start")(branch_cmd.run)
app.command("push")(push_cmd.run)
app.command("issue")(issue_cmd.run)
app.command("audit")(gitflow_cmd.audit)
app.command("rules")(gitflow_cmd.rules_)
app.command("prune")(prune)
