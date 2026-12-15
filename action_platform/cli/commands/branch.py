"""`action-platform branches start` command."""

from __future__ import annotations

from pathlib import Path

import typer

from action_platform.cli.commands.deploy import _remote_app
from action_platform.core.flow import gitflow
from action_platform.core.wiring import wired
from action_platform.remote import credentials
from action_platform.remote.branch import hosted, refused, start_through
from action_platform.runtime.logging import logger


def run(
    kind: str = typer.Argument(
        ...,
        help="feature | bugfix | hotfix | release | "
        + " | ".join(
            k
            for k in sorted(gitflow.current().kinds)
            if k not in {"feature", "bugfix", "hotfix", "release"}
        ),
    ),
    code: str = typer.Argument(
        ..., help="Issue or ticket code: 42, PROJ-123, 1.4.0 for release"
    ),
    slug: str | None = typer.Argument(None, help="Optional words appended as a slug"),
    push: bool = typer.Option(
        True, "--push/--no-push", help="Push the new branch upstream"
    ),
    from_ref: str | None = typer.Option(
        None,
        "--from",
        help="Create the branch from this ref (<base> or origin/<base>) without checking out the base",
    ),
    worktree: Path | None = typer.Option(
        None, "--worktree", help="Create the branch in a new git worktree at this path"
    ),
    in_worktree: bool = typer.Option(
        False,
        "--in-worktree",
        help="Create the branch in a new git worktree at .worktrees/<kind>-<code> of this checkout",
    ),
) -> None:
    """Start a branch: checkout the right base (develop or main), pull, create <kind>/<code>; a release branch reaches the code host through the platform."""
    cwd = Path.cwd()

    in_worktree = in_worktree is True

    if worktree and in_worktree:
        raise typer.BadParameter("pass --worktree or --in-worktree, not both")

    where = worktree or in_worktree

    if hosted(kind, push):
        if credentials.load() is None:
            raise refused(kind)

        remote, _, row = _remote_app(None)
        branch = start_through(
            remote, row.registry_id, cwd, kind, code, slug, from_ref, where
        )
    else:
        branch = wired.gitflow(cwd).start(
            kind, code, slug, push=push, from_ref=from_ref, worktree=where
        )

    logger.info(
        "on %s (from %s)%s",
        branch.name,
        branch.base,
        " — pushed" if branch.pushed else "",
    )

    if branch.path:
        logger.info("worktree at %s", branch.path)
