"""`action-platform gitflow audit | rules` commands."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import typer
from rich.console import Console

from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow import gitflow, hooks
from action_platform.core.flow.local.repository import Repository
from action_platform.core.wiring import wired

console = Console()


app = typer.Typer(
    help="Git-flow: audit the branch and commits, or print the rules.",
    invoke_without_command=True,
)

SINCE = typer.Option(
    None,
    "--since",
    help="Check commits after this ref (default: merge base with develop/main)",
)
INSTALL = typer.Option(
    False,
    "--install-hooks",
    help="Install the bundled git hooks into .git/hooks and exit",
)
FIX = typer.Option(
    False,
    "--fix",
    help="Reinstall the git hooks when an installed one is broken, then audit",
)


@app.callback()
def main(
    ctx: typer.Context,
    since: str | None = SINCE,
    install: bool = INSTALL,
    fix: bool = FIX,
) -> None:
    """Git-flow: audit the branch and commits, or print the rules."""
    if ctx.invoked_subcommand is None:
        audit(since, install, fix)


@app.command("audit")
def audit(since: str | None = SINCE, install: bool = INSTALL, fix: bool = FIX) -> None:
    """Check the current branch and commits against git-flow and Conventional Commits."""
    cwd = Path.cwd()

    if install:
        report = wired.gitflow(cwd).install_hooks()

        if report:
            console.print(f"[green]hooks installed[/green] ({report.directory})")

            for name in report.preserved:
                console.print(
                    f"  kept your {name} as {name}.pre-action-platform; it still runs after ours"
                )
        elif report.skipped:
            console.print(f"[yellow]{report.skipped}[/yellow]")
        else:
            raise ActionPlatformError("not a git repository")

        return

    flow = wired.gitflow(cwd)

    if fix and flow.hook_faults():
        repaired = flow.install_hooks()

        if repaired:
            console.print(
                f"[green]git hooks reinstalled[/green] ({repaired.directory})"
            )
        elif repaired.skipped:
            console.print(f"[yellow]{repaired.skipped}[/yellow]")

    report = flow.audit(since=since)
    console.print(
        f"branch [bold]{report.branch}[/bold], {report.checked_commits} commit(s) checked"
    )

    if report.behind:
        console.print(
            f"[yellow]develop behind {report.stable}: {len(report.behind)} commit(s)[/yellow]"
        )

        for missing in report.behind:
            console.print(f"  {missing.sha[:7]} {missing.subject}")

    for fault in report.hooks:
        console.print(f"[yellow]![/yellow] {fault}")

    if report.hooks and not fix:
        console.print(
            "[yellow]run action-platform gitflow audit --fix to reinstall the hooks[/yellow]"
        )

    if report.ok:
        console.print("[green]git-flow ok[/green]")
        return

    for problem in report.problems:
        console.print(f"[red]✗[/red] {problem}")

    raise typer.Exit(code=1)


@app.command("rules")
def rules_() -> None:
    """The git-flow rules every project follows: branch kinds, their base and merge target, protected branches, commit format."""
    typer.echo(json.dumps(gitflow.summary(), indent=2))


def check(
    what: str = typer.Argument(..., help="branch, commit-msg or protect"),
    values: list[str] = typer.Argument(
        None,
        help="The branch name, the message or its file, the branch and the message",
    ),
) -> None:
    """One git-flow rule, the way the git hooks ask it — through the core, so a plugin that changed the rules is obeyed."""
    values = list(values or [])
    rules = gitflow.current()

    if what == "branch":
        problem = rules.check_branch(values[0] if values else "")
    elif what == "commit-msg":
        message = values[0] if values else ""
        source = Path(message)

        if source.is_file():
            lines = source.read_text(encoding="utf-8", errors="replace").splitlines()
            message = "\n".join(line for line in lines if not line.startswith("#"))

        problem = rules.check_commit(message)
    elif what == "protect":
        problem = rules.check_protected(
            values[0] if values else "", values[1] if len(values) > 1 else ""
        )
    else:
        raise ActionPlatformError(
            f"unknown check {what!r}: branch, commit-msg or protect"
        )

    if problem:
        typer.echo(f"::error::{problem}", err=True)

        raise typer.Exit(code=1)


def hook(
    name: str = typer.Argument(..., help=", ".join(hooks.NAMES)),
    values: list[str] = typer.Argument(None, help="The arguments git passed the hook"),
) -> None:
    """What a git hook shim runs: the hook's git-flow checks on the repository in the working directory."""
    values = list(values or [])
    repo = Repository(Path.cwd())

    if name == "pre-commit":
        problems = hooks.pre_commit(repo)
    elif name == "commit-msg":
        problems = hooks.commit_msg(repo, values[0] if values else "")
    elif name == "pre-push":
        problems = hooks.pre_push(repo, sys.stdin)
    else:
        raise ActionPlatformError(f"unknown hook {name!r}: {', '.join(hooks.NAMES)}")

    for problem in problems:
        typer.echo(f"::error::{problem}", err=True)

    if problems:
        raise typer.Exit(code=1)
