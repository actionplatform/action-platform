"""`action-platform branches push` command: commit the named files and push the current branch after the git-flow audit — through the hosted platform, with its credentials and a job that records who pushed, when the CLI is logged in to one."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli.commands.agents import SESSION_ID, in_session
from action_platform.cli.commands.deploy import _remote_app
from action_platform.core.exception import ActionPlatformError
from action_platform.core.wiring import wired
from action_platform.remote import credentials
from action_platform.remote.push import push_through
from action_platform.remote.schemas import JobQueued

console = Console()


def run(
    paths: list[str] | None = typer.Argument(
        None, help="Files to commit before pushing, staged by name"
    ),
    message: str | None = typer.Option(
        None, "-m", "--message", help="Conventional Commit message for the named files"
    ),
    app: str | None = typer.Option(
        None,
        "--app",
        help="App id or name on the platform; default: this repository's project name",
    ),
    local: bool = typer.Option(
        False,
        "--local",
        help="Push with this machine's git credentials instead of through the platform",
    ),
    pull_request: bool = typer.Option(
        False,
        "--pr",
        help="Also open the pull request, or update the one already open for the branch",
    ),
    title: str | None = typer.Option(None, "--title", help="Pull request title"),
    body: str | None = typer.Option(
        None,
        "--body",
        help="Pull request description; on an open pull request it replaces the current one",
    ),
    draft: bool = typer.Option(False, "--draft"),
    session: str | None = SESSION_ID,
) -> None:
    """Commit the named files and push the current branch: git-flow audited, never forced, never to a protected branch."""
    cwd = Path.cwd()
    flow = wired.gitflow(cwd)

    if paths or message:
        if not (paths and message):
            raise ActionPlatformError("name the files and give -m together")

        flow.commit(list(paths), message)

    if local or credentials.load() is None:
        _push_locally(cwd, pull_request, title, body, draft)
        return

    remote, _, row = _remote_app(app)
    answer = push_through(
        remote,
        row.registry_id,
        cwd,
        pull_request,
        title,
        body,
        draft,
        **in_session(session),
    )

    if isinstance(answer, JobQueued):
        console.print(
            f"push is {answer.status}: action-platform admin jobs logs {answer.job} --follow"
        )
        return

    console.print(
        f"[green]pushed[/green] {escape(answer.branch)} through the platform: "
        f"{len(answer.commits)} commit(s){' — branch created' if answer.created else ''}"
    )

    if answer.pull_request is not None:
        pr = answer.pull_request
        state = "updated" if pr.updated else "already open" if pr.existing else "opened"
        console.print(f"[green]{state}[/green] #{pr.number} {pr.url}")


def _push_locally(
    cwd: Path, pull_request: bool, title: str | None, body: str | None, draft: bool
) -> None:
    flow = wired.gitflow(cwd)
    pushed = flow.push()
    console.print(
        f"[green]pushed[/green] {escape(pushed.branch)} with this machine's git credentials: "
        f"{len(pushed.commits)} commit(s) — not through a platform, so no job records it"
    )

    if pull_request:
        ref = flow.open_pr(title=title, body=body, draft=draft)
        state = (
            "updated" if ref.updated else "already open" if ref.existing else "opened"
        )
        console.print(f"[green]{state}[/green] #{ref.number} {ref.url}")
