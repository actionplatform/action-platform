"""`action-platform install` command."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.core import project_types
from action_platform.core.scaffold import installer as installing

console = Console()


def run(
    type_: str = typer.Option("web", "--type", help=project_types.names()),
    language: str | None = typer.Option(
        None,
        "--language",
        help="python, go, node, php, java, kotlin, rust, ruby, csharp, elixir, swift, scala, shell, or none for no quality config (default: detected)",
    ),
    ci: str | None = typer.Option(
        None,
        "--ci",
        help="github, gitlab, jenkins, bitbucket, or none for no pipeline files (default: platform.toml, else the CI the repository already has, else from the remote)",
    ),
    version: str | None = typer.Option(
        None,
        "--version",
        help="LAST_VERSION to start from (default: the newest release tag, else the manifest's version, else the newest CHANGELOG entry, else 0.0.0)",
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be created"),
) -> None:
    """Install the platform in this repository: platform.toml, code quality, CI files (never overwritten) and git hooks into .git/hooks (always refreshed)."""
    plan = installing.install(
        Path.cwd(),
        type_=type_,
        language=language,
        ci=ci,
        dry_run=dry_run,
        version=version,
    )
    verb = "would create" if dry_run else "created"
    console.print(
        f"[bold]{plan.root.name}[/bold] — {plan.language} {plan.type}, ci {plan.ci}"
    )

    for warning in plan.warnings:
        console.print(f"  [yellow]![/yellow] {warning}")

    seeded = {s.file: s for s in plan.seeds}

    for rel in plan.created:
        note = (
            f" {seeded[rel].version} from {escape(seeded[rel].source)}"
            if rel in seeded
            else ""
        )
        console.print(f"  [green]+[/green] {rel}{note}  ({verb})")

    for rel in plan.skipped:
        console.print(f"  [dim]= {rel}  (exists, kept)[/dim]")

    if plan.ci_snippet:
        console.print(
            "\n  Jenkinsfile kept. Load the library at its top and add these stages to its pipeline to run the platform's checks:\n"
        )
        console.print(plan.ci_snippet, markup=False, highlight=False)

    for name in plan.hooks_preserved:
        console.print(
            f"  kept your {name} as {name}.pre-action-platform; it still runs after ours"
        )

    if plan.hooks_skipped:
        console.print(f"[yellow]{plan.hooks_skipped}[/yellow]")

    if plan.hooks_installed:
        console.print(
            "  [green]✓[/green] git hooks installed (.git/hooks, unversioned)"
        )

    if dry_run or not plan.created:
        return

    console.print(
        "\nnext: review the files, then "
        '[bold]git add -A && git commit -m "chore(platform): install action-platform"[/bold] '
        "— chore(platform) commits are allowed on main"
    )
