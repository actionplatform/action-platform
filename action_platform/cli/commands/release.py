"""`action-platform release` command."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.bootstrap import project
from action_platform.cli.apply import DRY_RUN, YES, confirmed
from action_platform.cli.commands.deploy import queued
from action_platform.core.exception import ActionPlatformError
from action_platform.remote.link import Link, linked
from action_platform.remote.schemas import JobQueued
from action_platform.runtime.logging import logger

console = Console()

LEVEL = typer.Argument("patch", help="patch | minor | major | X.Y.Z")
RC = typer.Option(
    None,
    "--rc/--stable",
    help="Pre-release X.Y.Z-rc.N (default: rc off main/master, stable on them)",
)
COMPONENT = typer.Option(
    None,
    "--component",
    "-c",
    help="Release one [components.<name>] of platform.toml (tag <name>/vX.Y.Z) instead of the repository",
)


def run(
    level: str = LEVEL,
    dry_run: bool = typer.Option(False, "--dry-run"),
    rc: bool | None = RC,
    component: str | None = COMPONENT,
) -> None:
    """Bump version, generate changelog, tag, and publish release. Off main/master it cuts an rc. On main, master or develop the bump lands through a release/X.Y.Z pull request merged once its checks pass, and the merge commit is tagged. On a project linked to the platform you are logged in to, the platform cuts it from this branch, with its approval policies."""
    cut(level, dry_run, rc, component)


def create(
    level: str = LEVEL,
    yes: bool = YES,
    rc: bool | None = RC,
    component: str | None = COMPONENT,
    dry_run: bool = DRY_RUN,
) -> None:
    """Bump version, generate changelog, tag, and publish a release. A dry run unless --yes. Off main/master it cuts an rc. On main, master or develop the bump lands through a release/X.Y.Z pull request merged once its checks pass, and the merge commit is tagged. On a project linked to the platform you are logged in to, the platform cuts it from this branch, with its approval policies."""
    yes = confirmed(yes, dry_run)
    cut(level, not yes, rc, component)

    if not yes:
        console.print("dry run: run again with --yes to release")


def cut(level: str, dry_run: bool, rc: bool | None, component: str | None) -> None:
    link = linked(Path.cwd())

    if link:
        _remote(link, level, dry_run, rc, component)
        return

    ctx = project().release(
        level=level, dry_run=dry_run, prerelease=rc, component=component
    )

    for number, step in enumerate(ctx.steps, 1):
        logger.info("%s %d. %s", "would" if dry_run else "did", number, step)

    if ctx.pull_request:
        logger.info("pull request: %s", ctx.pull_request)

    for warning in ctx.warnings:
        logger.warning("%s", warning)

    logger.info("release done: %s", ctx.next_version)


def _remote(
    link: Link, level: str, dry_run: bool, rc: bool | None, component: str | None
) -> None:
    if rc is not None:
        raise ActionPlatformError(
            f"{link.server} cuts an rc off main/master and a stable release on them: "
            "drop --rc/--stable"
        )

    answer = link.release(level, dry_run, component)

    if isinstance(answer, JobQueued):
        queued(answer, "release", link.server)
        return

    for number, step in enumerate(answer.steps, 1):
        console.print(f"{'would' if dry_run else 'did'} {number}. {escape(step)}")

    if answer.pull_request:
        console.print(f"pull request: {escape(answer.pull_request)}")

    for warning in answer.warnings:
        console.print(f"warning: {escape(warning)}")

    console.print(f"release {'planned' if dry_run else 'done'}: {answer.next}")
