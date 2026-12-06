"""`action-platform host settings …` — read-only checks of the repositories of the code host the organization has connected, through the platform the CLI is logged in to; JSON on stdout."""

from __future__ import annotations

import typer
from pydantic import BaseModel

from action_platform.remote.client import Remote

app = typer.Typer(
    help="Branch protection and settings of the organization's repositories on its code host.",
    no_args_is_help=True,
)

Organization = typer.Option(
    None,
    "--organization",
    help="Organization id or slug, for a token that spans every one",
)


Host = typer.Option(
    None,
    "--host",
    help="Code host kind (github, gitlab, bitbucket); the connected one if empty",
)


def _print(model: BaseModel) -> None:
    typer.echo(model.model_dump_json(indent=2))


@app.command("branch-protection")
def branch_protection(
    repo: str | None = typer.Option(None, help="Only this repository"),
    organization: str | None = Organization,
    host: str | None = Host,
) -> None:
    """Protection of each repository's default branch."""
    _print(Remote.from_credentials().branch_protection(repo, organization, host))


@app.command("repo-settings")
def repo_settings(
    repo: str | None = typer.Option(None, help="Only this repository"),
    organization: str | None = Organization,
    host: str | None = Host,
) -> None:
    """Settings of each repository."""
    _print(Remote.from_credentials().repo_settings(repo, organization, host))


@app.command("set")
def set_repo_settings(
    delete_branch_on_merge: bool | None = typer.Option(
        None,
        "--delete-branch-on-merge/--keep-branch-on-merge",
        help="Delete a pull request's head branch when it merges",
    ),
    allow_auto_merge: bool | None = typer.Option(
        None, "--allow-auto-merge/--no-auto-merge", help="Allow auto-merge"
    ),
    repo: str | None = typer.Option(None, help="Only this repository"),
    apply: bool = typer.Option(False, help="Write it; without, a dry run"),
    organization: str | None = Organization,
    host: str | None = Host,
) -> None:
    """Turn repository settings on or off across the organization's repositories."""
    _print(
        Remote.from_credentials().set_repo_settings(
            delete_branch_on_merge, allow_auto_merge, repo, apply, organization, host
        )
    )


@app.command("default")
def repo_settings_default(organization: str | None = Organization) -> None:
    """The settings written on a repository when its app is added or imported."""
    _print(Remote.from_credentials().repo_settings_default(organization))


@app.command("set-default")
def set_repo_settings_default(
    delete_branch_on_merge: bool | None = typer.Option(
        None,
        "--delete-branch-on-merge/--keep-branch-on-merge",
        help="Delete a pull request's head branch when it merges",
    ),
    allow_auto_merge: bool | None = typer.Option(
        None, "--allow-auto-merge/--no-auto-merge", help="Allow auto-merge"
    ),
    organization: str | None = Organization,
) -> None:
    """Replace the default: a setting left out stops being written."""
    _print(
        Remote.from_credentials().set_repo_settings_default(
            delete_branch_on_merge, allow_auto_merge, organization
        )
    )
