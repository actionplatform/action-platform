"""`action-platform live <verb>` — publish Action Studio's tasks and routines to Live, and read whether the account may."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import typer
from pydantic import ValidationError
from rich.console import Console
from rich.markup import escape

from action_platform.core import home
from action_platform.core.exception import ActionPlatformError
from action_platform.remote.client import Remote, RemoteError
from action_platform.remote.schemas import LiveBatchResult, LiveStatus

console = Console()

app = typer.Typer(
    help="Publish Action Studio's tasks and routines to Live, and check the link. Studio hands `push` a batch file; it never holds a token.",
    no_args_is_help=True,
)

MAX_BYTES = 256 * 1024
MAX_EVENTS = 500

OK = 0
FAILED = 1
BAD_FILE = 2
NO_WRITE = 3
TOO_LARGE = 4
RATE_LIMITED = 5

FILE = typer.Option(
    ...,
    "--file",
    help="The batch file: JSON shaped like the body of POST /api/v1/live/events",
)
PROFILE = typer.Option(
    "",
    "--profile",
    envvar="AP_PROFILE",
    help="Use the credentials kept in ~/.action-platform/<profile>",
)
JSON = typer.Option(False, "--json", help="Print the platform's answer as JSON")


def _use(profile: str) -> None:
    if profile:
        os.environ["AP_PROFILE"] = profile
        home.profile()


def _fail(message: str, code: int, as_json: bool, **extra: Any) -> typer.Exit:
    if as_json:
        typer.echo(json.dumps({"error": message, "exit_code": code, **extra}))
    else:
        console.print(f"[red]error:[/red] {escape(message)}")

    return typer.Exit(code)


def _batch(path: Path, as_json: bool) -> dict:
    """The batch the file holds; a missing, unreadable, oversized or misshapen file ends the command before anything is sent."""
    try:
        size = path.stat().st_size
    except OSError:
        raise _fail("the batch file cannot be read", BAD_FILE, as_json) from None

    if size > MAX_BYTES:
        raise _fail(
            f"the batch file is over {MAX_BYTES // 1024} KB: split it",
            TOO_LARGE,
            as_json,
        )

    try:
        body = json.loads(path.read_bytes())
    except (OSError, ValueError):
        raise _fail("the batch file is not valid JSON", BAD_FILE, as_json) from None

    machine = body.get("machine") if isinstance(body, dict) else None
    events = body.get("events") if isinstance(body, dict) else None

    if not isinstance(machine, dict) or not isinstance(events, list):
        raise _fail(
            'the batch file must be {"machine": {...}, "events": [...]}',
            BAD_FILE,
            as_json,
        )

    if len(events) > MAX_EVENTS:
        raise _fail(
            f"the batch file has more than {MAX_EVENTS} events: split it",
            TOO_LARGE,
            as_json,
        )

    return body


def _refused(error: RemoteError, as_json: bool) -> typer.Exit:
    """The exit a refusal from the platform maps to; the body of the answer is never echoed."""
    if error.status == 403:
        return _fail(
            "the token cannot publish: it needs scope write", NO_WRITE, as_json
        )

    if error.status == 413:
        return _fail("the platform refused the batch as too large", TOO_LARGE, as_json)

    if error.status == 429:
        wait = error.retry_after

        return _fail(
            "rate limited" + (f": retry in {wait} seconds" if wait else ""),
            RATE_LIMITED,
            as_json,
            retry_after=wait,
        )

    return _fail(f"the platform answered {error.status}", FAILED, as_json)


def _summary(result: LiveBatchResult) -> str:
    return (
        f"accepted {result.accepted}, duplicates {result.duplicates}, "
        f"rejected {len(result.rejected)}"
    )


@app.command("push")
def push(
    file: Path = FILE,
    profile: str = PROFILE,
    as_json: bool = JSON,
) -> None:
    """Send a batch file to Live with the credentials of the profile.

    The file is JSON shaped like the body of POST /api/v1/live/events:
    {"machine": {"id", "name", "os", "studio_version"}, "events": [{"seq", "type", "at", "app", "data"}]},
    at most 500 events and 256 KB. It is read once and never deleted.

    Exit codes: 0 sent (events the platform rejected are in the answer), 1 any other failure,
    2 bad file (missing, not JSON, wrong shape), 3 token without write scope,
    4 batch too large (file over 256 KB, or the platform answered 413),
    5 rate limited (the wait in seconds is printed).
    """
    _use(profile)
    body = _batch(file, as_json)

    try:
        result = Remote.from_credentials().live_push(body)
    except RemoteError as error:
        raise _refused(error, as_json) from None
    except ActionPlatformError as error:
        raise _fail(str(error), FAILED, as_json) from None
    except ValidationError:
        raise _fail(
            "the platform's answer was not understood", FAILED, as_json
        ) from None

    if as_json:
        typer.echo(result.model_dump_json(indent=2))

        return

    console.print(_summary(result))

    for rejection in result.rejected:
        console.print(
            f"  [yellow]seq {rejection.seq}[/yellow] {escape(rejection.reason)}"
        )


@app.command("status")
def status(profile: str = PROFILE, as_json: bool = JSON) -> None:
    """Whether the account may publish to Live, and which projects share.

    Exit codes: 0 the token can publish, 1 any other failure, 3 the token cannot publish.
    """
    _use(profile)

    try:
        found = Remote.from_credentials().live_status()
    except RemoteError as error:
        raise _refused(error, as_json) from None
    except ActionPlatformError as error:
        raise _fail(str(error), FAILED, as_json) from None
    except ValidationError:
        raise _fail(
            "the platform's answer was not understood", FAILED, as_json
        ) from None

    _show(found, as_json)

    if not found.can_publish:
        raise typer.Exit(NO_WRITE)


def _show(found: LiveStatus, as_json: bool) -> None:
    if as_json:
        typer.echo(found.model_dump_json(indent=2))

        return

    console.print(
        "can publish: "
        + ("yes" if found.can_publish else "no: the token needs scope write")
    )

    for project in found.projects:
        mark = "[green]on[/green]" if project.enabled else "[dim]off[/dim]"
        console.print(f"  {escape(project.name)} {mark}")
