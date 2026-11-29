"""Old command names that keep working for one release."""

from __future__ import annotations

import functools
from collections.abc import Callable
from typing import Any

import typer


def notice(old: str, new: str) -> None:
    typer.echo(
        f"`{old}` is now `{new}`; the old name goes away in the next minor release",
        err=True,
    )


def command(old: str, new: str, target: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(target)
    def run(*args: Any, **kwargs: Any) -> Any:
        notice(old, new)

        return target(*args, **kwargs)

    return run


def group(old: str, new: str, target: typer.Typer) -> typer.Typer:
    alias = typer.Typer(help=target.info.help, no_args_is_help=True)
    alias.registered_commands.extend(target.registered_commands)
    alias.registered_groups.extend(target.registered_groups)

    @alias.callback()
    def main() -> None:
        notice(old, new)

    return alias
