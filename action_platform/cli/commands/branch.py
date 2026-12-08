"""`action-platform branch` command."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import typer

from action_platform.cli.commands.deploy import _remote_app
from action_platform.core.flow import gitflow
from action_platform.core.flow.workflow import Branch, BranchError
from action_platform.core.wiring import wired
from action_platform.remote import credentials
from action_platform.runtime.logging import logger

HOSTED_KINDS = frozenset({"release"})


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
) -> None:
    """Start a branch: checkout the right base (develop or main), pull, create <kind>/<code>; a release branch reaches the code host through the platform."""
    hosted = push and kind in HOSTED_KINDS

    if hosted and credentials.load() is None:
        raise BranchError(
            f"{kind}/* branches are created on the code host only by the platform's GitHub App: "
            "a push with your own git credentials is refused (GH013 repository rule violations). "
            "Log in with `action-platform login <server>` so the platform creates it, "
            "or pass --no-push for a local-only branch"
        )

    branch = wired.gitflow(Path.cwd()).start(
        kind,
        code,
        slug,
        push=push and not hosted,
        from_ref=from_ref,
        worktree=worktree,
    )

    if hosted:
        branch = _create_on_platform(branch, kind, code, slug)

    logger.info(
        "on %s (from %s)%s",
        branch.name,
        branch.base,
        " — pushed" if branch.pushed else "",
    )

    if branch.path:
        logger.info("worktree at %s", branch.path)


def _create_on_platform(
    branch: Branch, kind: str, code: str, slug: str | None
) -> Branch:
    remote, _, row = _remote_app(None)
    remote.start_branch(row.registry_id, kind, code, slug, push=True)
    repo = wired.gitflow(branch.path or Path.cwd()).repo
    repo.fetch(tags=False)
    repo.run(["branch", f"--set-upstream-to=origin/{branch.name}", branch.name])

    return replace(branch, pushed=True)
