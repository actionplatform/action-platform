"""`action-platform context <verb>` — the Markdown notes kept on an app or a project of the platform."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli import alias
from action_platform.cli.apply import DRY_RUN, confirmed
from action_platform.cli.commands import deploy as deploy_cmd
from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import OPERATIONS
from action_platform.remote.client import Remote
from action_platform.remote.schemas import ContextEntries, ContextEntry

console = Console()

app = typer.Typer(
    help="Markdown notes kept on an app or a project of the platform: decisions, conventions, who to ask. The MCP tools and the context prompts read them.",
    no_args_is_help=True,
)

APP = typer.Option(
    None,
    "--app",
    help="App id or name on the platform; default: this repository's app",
)
PROJECT = typer.Option(
    None,
    "--project",
    help="Project id or slug: its own entries instead of an app's",
)
ENTRY = typer.Argument(..., help="Entry id from `context list`")
TAG = typer.Option(None, "--tag", help="Only the entries with this tag")
TAGS = typer.Option(
    None,
    "--tag",
    help="A tag (letters, digits, `.`, `_`, `-`); repeat for several, up to 10",
)
BODY = typer.Option(None, "--body", help="Markdown, at most 8 KB")
FILE = typer.Option(
    None,
    "--file",
    exists=True,
    dir_okay=False,
    readable=True,
    help="Read the Markdown body from this file",
)
JSON = typer.Option(False, "--json", help="Print the answer as JSON")


def _owner(
    app_: str | None, project: str | None
) -> tuple[Remote, str, str | None, str | None]:
    """The client, the project id, the app id (None for the project's own entries) and the organization."""
    if app_ and project:
        raise ActionPlatformError("give --app or --project, not both")

    if project:
        remote = Remote.from_credentials()
        row = next((r for r in remote.projects() if project in (r.id, r.slug)), None)

        if row is None:
            raise ActionPlatformError(
                f"no project {project!r} on the platform: `action-platform login` and check the name"
            )

        return remote, row.id, None, row.organization.id if row.organization else None

    remote, row, ref = deploy_cmd._remote_app(app_)

    return remote, row.id, ref.id, row.organization.id if row.organization else None


def _body(body: str | None, file: Path | None) -> str | None:
    if body is not None and file is not None:
        raise ActionPlatformError("give --body or --file, not both")

    if file is not None:
        return file.read_text(encoding="utf-8")

    return body


def _line(entry: ContextEntry) -> None:
    tags = " ".join(f"#{t}" for t in entry.tags)
    console.print(
        f"[bold]{escape(entry.id)}[/bold] {escape(entry.title)} [dim]{escape(tags)}[/dim]"
    )


def _show(found: ContextEntries, as_json: bool) -> None:
    if as_json:
        typer.echo(found.model_dump_json(indent=2))

        return

    if not found.items:
        console.print("no context entries")

    for entry in found.items:
        _line(entry)


def listing(
    app_: str | None = APP,
    project: str | None = PROJECT,
    tag: str | None = TAG,
    as_json: bool = JSON,
) -> None:
    """The entries of the app (or of the project with --project), last changed first."""
    remote, project_id, app_id, org = _owner(app_, project)
    _show(
        remote.context_entries(project_id, app_id, tag=tag, organization=org), as_json
    )


def search(
    query: str = typer.Argument(
        ..., help="Text matched in titles and bodies, any case"
    ),
    app_: str | None = APP,
    project: str | None = PROJECT,
    tag: str | None = TAG,
    as_json: bool = JSON,
) -> None:
    """The entries whose title or body contains the text (plain text, case-insensitive)."""
    remote, project_id, app_id, org = _owner(app_, project)
    _show(
        remote.context_entries(project_id, app_id, q=query, tag=tag, organization=org),
        as_json,
    )


def get(
    entry: str = ENTRY,
    app_: str | None = APP,
    project: str | None = PROJECT,
    as_json: bool = JSON,
) -> None:
    """One entry: its title, tags and Markdown body."""
    remote, project_id, app_id, org = _owner(app_, project)
    found = remote.context_entry(project_id, entry, app_id, org)

    if as_json:
        typer.echo(found.model_dump_json(indent=2))

        return

    _line(found)
    typer.echo(found.body)


def create(
    title: str = typer.Option(..., "--title", help="Up to 200 characters"),
    body: str | None = BODY,
    file: Path | None = FILE,
    tags: list[str] | None = TAGS,
    app_: str | None = APP,
    project: str | None = PROJECT,
) -> None:
    """Add an entry to the app (or the project with --project). Needs app.configure (developer or higher)."""
    text = _body(body, file)
    remote, project_id, app_id, org = _owner(app_, project)
    made = remote.create_context_entry(
        project_id,
        {"title": title, "body": text or "", "tags": tags or []},
        app_id,
        org,
    )
    _line(made)


def update(
    entry: str = ENTRY,
    title: str | None = typer.Option(None, "--title", help="New title"),
    body: str | None = BODY,
    file: Path | None = FILE,
    tags: list[str] | None = TAGS,
    app_: str | None = APP,
    project: str | None = PROJECT,
) -> None:
    """Change an entry's title, body or tags; what is not given stays, and --tag replaces every tag. Needs app.configure (developer or higher)."""
    text = _body(body, file)
    payload: dict = {
        k: v for k, v in (("title", title), ("body", text)) if v is not None
    }

    if tags:
        payload["tags"] = tags

    if not payload:
        raise ActionPlatformError(
            "give --title, --body, --file or --tag: nothing to change"
        )

    remote, project_id, app_id, org = _owner(app_, project)
    _line(remote.update_context_entry(project_id, entry, payload, app_id, org))


def delete(
    entry: str = ENTRY,
    yes: bool = deploy_cmd.YES,
    app_: str | None = APP,
    project: str | None = PROJECT,
    dry_run: bool = DRY_RUN,
) -> None:
    """Delete an entry; there is no history to bring it back. A dry run unless --yes. Needs app.configure and the maintainer role or higher."""
    yes = confirmed(yes, dry_run)
    remote, project_id, app_id, org = _owner(app_, project)
    found = remote.context_entry(project_id, entry, app_id, org)

    if not yes:
        console.print(
            f"would delete context entry {escape(found.id)}: {escape(found.title)}"
        )
        console.print("dry run: run again with --yes to delete it")

        return

    remote.delete_context_entry(project_id, entry, app_id, org)
    console.print(f"deleted context entry {escape(found.id)}")


def proposals(app_: str | None = APP, as_json: bool = JSON) -> None:
    """The entries agent sessions proposed for the app; none is in its context until you save it."""
    remote, project_id, app_id, org = _owner(app_, None)
    found = remote.context_proposals(project_id, app_id or "", org)

    if as_json:
        typer.echo(found.model_dump_json(indent=2))

        return

    if not found.items:
        console.print("no proposed context entries")

    for entry in found.items:
        _line(entry)
        typer.echo(entry.body)


def save(
    entry: str = typer.Argument(..., help="Entry id from `context proposals`"),
    title: str | None = typer.Option(None, "--title", help="New title"),
    body: str | None = BODY,
    file: Path | None = FILE,
    tags: list[str] | None = TAGS,
    app_: str | None = APP,
) -> None:
    """Save a proposed entry into the app's context, with your edits. Needs app.configure (developer or higher)."""
    text = _body(body, file)
    payload: dict = {
        k: v for k, v in (("title", title), ("body", text)) if v is not None
    }

    if tags:
        payload["tags"] = tags

    remote, project_id, app_id, org = _owner(app_, None)
    _line(remote.save_context_proposal(project_id, app_id or "", entry, payload, org))


def discard(
    entry: str = typer.Argument(..., help="Entry id from `context proposals`"),
    app_: str | None = APP,
) -> None:
    """Discard a proposed entry; it never reaches the app's context."""
    remote, project_id, app_id, org = _owner(app_, None)
    remote.discard_context_proposal(project_id, app_id or "", entry, org)
    console.print(f"discarded proposed context entry {escape(entry)}")


app.command("list")(listing)
app.command("get")(get)
app.command("search")(search)
app.command("create")(create)
app.command("update")(update)
app.command("delete")(delete)
app.command("proposals")(proposals)
app.command("save")(save)
app.command("discard")(discard)

for tool, target in (
    ("context_create", create),
    ("context_update", update),
    ("context_delete", delete),
):
    for old in OPERATIONS[tool].legacy_cli:
        name = old.split()[-1]
        app.command(name, hidden=True)(
            alias.command(old, OPERATIONS[tool].command, target)
        )
