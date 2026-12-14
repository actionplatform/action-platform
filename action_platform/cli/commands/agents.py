"""`action-platform agent-sessions <verb>` — the coding agent runs registered on an app of the platform."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli.commands import deploy as deploy_cmd
from action_platform.core.exception import ActionPlatformError
from action_platform.remote.client import Remote
from action_platform.remote.schemas import AgentSession, AgentSessions

console = Console()

app = typer.Typer(
    help="The coding agent runs registered on an app: who works on what, with which agent, and how each ended.",
    no_args_is_help=True,
)

APP = typer.Option(
    None,
    "--app",
    help="App id or name on the platform; default: this repository's app",
)
SESSION = typer.Argument(..., help="Session id from `agent-sessions list`")
ISSUE = typer.Option(None, "--issue", help="The issue number or key")
BRANCH = typer.Option(None, "--branch", help="The git-flow branch")
JSON = typer.Option(False, "--json", help="Print the answer as JSON")


def _target(app_: str | None) -> tuple[Remote, str, str, str | None]:
    """The client, the project id, the app id and the organization."""
    remote, row, ref = deploy_cmd._remote_app(app_)

    return remote, row.id, ref.id, row.organization.id if row.organization else None


def _line(session: AgentSession) -> None:
    who = session.actor_name or session.actor_id or "?"
    where = " ".join(
        f"{k}:{v}"
        for k, v in (("issue", session.issue), ("branch", session.branch))
        if v
    )
    console.print(
        f"[bold]{escape(session.id)}[/bold] {escape(session.status)} {escape(session.title)} "
        f"[dim]{escape(session.provider)} {escape(who)} {escape(where)}[/dim]"
    )


def _show(found: AgentSession | AgentSessions, as_json: bool) -> None:
    if as_json:
        typer.echo(found.model_dump_json(indent=2))

        return

    if isinstance(found, AgentSession):
        _line(found)

        if found.summary:
            typer.echo(found.summary)

        return

    if not found.items:
        console.print("no agent sessions")

    for session in found.items:
        _line(session)


def listing(
    app_: str | None = APP,
    status: str | None = typer.Option(
        None,
        "--status",
        help="open, closed, running, waiting, done, cancelled or failed",
    ),
    actor: str | None = typer.Option(None, "--actor", help="A person's id, or `me`"),
    limit: int | None = typer.Option(None, "--limit", help="At most 100"),
    as_json: bool = JSON,
) -> None:
    """The app's agent sessions, newest first."""
    remote, project_id, app_id, org = _target(app_)
    _show(remote.agent_sessions(project_id, app_id, status, actor, limit, org), as_json)


def get(session: str = SESSION, app_: str | None = APP, as_json: bool = JSON) -> None:
    """One session, with its summary once closed."""
    remote, project_id, app_id, org = _target(app_)
    _show(remote.agent_session(project_id, app_id, session, org), as_json)


def create(
    provider: str = typer.Option(
        ...,
        "--provider",
        help="claude-code, codex, gemini-cli, copilot or another short name",
    ),
    title: str = typer.Option(..., "--title", help="What the session sets out to do"),
    model: str | None = typer.Option(None, "--model", help="The model the agent runs"),
    issue: str | None = ISSUE,
    branch: str | None = BRANCH,
    app_: str | None = APP,
    as_json: bool = JSON,
) -> None:
    """Open a session as the token's person; it starts running. Needs app.flow (developer or higher)."""
    remote, project_id, app_id, org = _target(app_)
    body = {
        k: v
        for k, v in (
            ("provider", provider),
            ("title", title),
            ("model", model),
            ("issue", issue),
            ("branch", branch),
        )
        if v is not None
    }
    _show(remote.create_agent_session(project_id, app_id, body, org), as_json)


def update(
    session: str = SESSION,
    status: str | None = typer.Option(None, "--status", help="running or waiting"),
    title: str | None = typer.Option(None, "--title", help="New title"),
    issue: str | None = ISSUE,
    branch: str | None = BRANCH,
    app_: str | None = APP,
    as_json: bool = JSON,
) -> None:
    """Change an open session; what is not given stays."""
    body = {
        k: v
        for k, v in (
            ("status", status),
            ("title", title),
            ("issue", issue),
            ("branch", branch),
        )
        if v is not None
    }

    if not body:
        raise ActionPlatformError(
            "give --status, --title, --issue or --branch: nothing to change"
        )

    remote, project_id, app_id, org = _target(app_)
    _show(remote.update_agent_session(project_id, app_id, session, body, org), as_json)


def close(
    session: str = SESSION,
    status: str = typer.Option("done", "--status", help="done, cancelled or failed"),
    summary: str | None = typer.Option(
        None, "--summary", help="Short Markdown: decisions and pitfalls, at most 8 KB"
    ),
    file: Path | None = typer.Option(
        None,
        "--file",
        exists=True,
        dir_okay=False,
        readable=True,
        help="Read the summary from this file",
    ),
    app_: str | None = APP,
    as_json: bool = JSON,
) -> None:
    """Close a session as done, cancelled or failed, with an optional summary."""
    if summary is not None and file is not None:
        raise ActionPlatformError("give --summary or --file, not both")

    text = file.read_text(encoding="utf-8") if file is not None else summary
    body = {"status": status, **({"summary": text} if text else {})}
    remote, project_id, app_id, org = _target(app_)
    _show(remote.close_agent_session(project_id, app_id, session, body, org), as_json)


app.command("list")(listing)
app.command("get")(get)
app.command("create")(create)
app.command("update")(update)
app.command("close")(close)
