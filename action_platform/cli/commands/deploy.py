"""`action-platform deploy | rollback | diagnose | destroy` commands."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.bootstrap import project as open_project
from action_platform.cli.apply import DRY_RUN, YES, confirmed
from action_platform.core.config import Config
from action_platform.core.context import Check
from action_platform.core.exception import (
    ActionPlatformError,
    CIServerMissing,
    DeployError,
)
from action_platform.core.facade import ActionPlatform
from action_platform.core.files import CONFIG_FILE
from action_platform.remote.client import Remote
from action_platform.remote.link import Link, app_link, resolve, without_app
from action_platform.remote.schemas import (
    AppRef,
    DeployResult,
    JobQueued,
    NameMove,
    ProjectRow,
    ReadinessCheck,
    ReadinessRow,
)
from action_platform.runtime.logging import logger

console = Console()

TARGET = typer.Option(
    None, "--target", help="Filter by target name (aws/lambda, docker, ...)"
)
STAGE = typer.Option(
    None,
    "--stage",
    "--scope",
    help="The scope to deploy to (default: prod on main/master, else dev)",
)
APP = typer.Option(
    None,
    "--app",
    help="App id or name on the platform; default: this repository's project name",
)
ON_APP = typer.Option(
    None,
    "--app",
    help="App id or name on the platform the CLI is logged in to: run it there for that app from any directory; default: the app this checkout is",
)
REASON = typer.Option(
    None,
    "--reason",
    help="Why it ships now; on a linked project the platform's approvers read it, and a hotfix during a freeze needs one",
)
SKIP_GATE = typer.Option(
    None,
    "--skip-gate",
    help="Skip a gate of the target's workflow (a name from gates in its [[deploy.targets]]); needs --reason, and on the platform project.manage",
)
LIST_LIMIT = 10
LIMIT = typer.Option(
    LIST_LIMIT,
    "--limit",
    min=1,
    max=200,
    help="How many of the latest deployments to list",
)
SCOPE_FILTER = typer.Option(
    None, "--stage", "--scope", help="Only the deployments of this scope"
)
TARGET_FILTER = typer.Option(
    None, "--target", help="Only the deployments of this target"
)
SYNC = typer.Option(
    False,
    "--sync",
    help="Ask the observed pipelines for new runs and verify versions first",
)


def _tool() -> ActionPlatform:
    return open_project()


def _here(error: CIServerMissing) -> DeployError:
    return DeployError(f"{error}: {without_app(Path.cwd())}")


def queued(answer: JobQueued, action: str, server: str, app: str | None = None) -> None:
    """Print what the platform queued: the approval it waits for, or how to follow a deployment."""
    if answer.approval:
        console.print(f"waiting for approval: {escape(answer.approval)}")
        return

    follow = ""

    if action in ("deploy", "rollback"):
        on_app = f" --app {app}" if app else ""
        follow = f": action-platform deployments logs --follow{on_app}"

    console.print(f"{action} is {answer.status} on {escape(server)}{escape(follow)}")


def _handed(
    answer: list[DeployResult] | JobQueued,
    action: str,
    server: str,
    app: str | None = None,
) -> None:
    """Print what the platform answered to a deploy or rollback it runs; a failed target fails the command."""
    if isinstance(answer, JobQueued):
        queued(answer, action, server, app)
        return

    for r in answer:
        mark = "ok" if r.ok else "[red]failed[/red]"

        if not r.ok and r.failure:
            mark += f" ({r.failure})"

        console.print(
            f"[bold]{escape(r.target)}[/bold] {mark} {escape(r.version)}"
            + (f" {escape(r.url)}" if r.url else "")
        )

    failed = next((r for r in answer if not r.ok), None)

    if failed:
        raise DeployError(failed.error or f"{failed.target} failed")


VERSION = typer.Option(
    None,
    "--version",
    help="Release to ship (tag v<version>); default: the tag HEAD sits on",
)


def run(
    target: str | None = TARGET,
    stage: str | None = STAGE,
    dry_run: bool = typer.Option(False, "--dry-run"),
    version: str | None = VERSION,
    reason: str | None = REASON,
    app: str | None = ON_APP,
    skip_gate: list[str] | None = SKIP_GATE,
) -> None:
    """Ship a release to the [deploy] target in platform.toml — a tag, never a working tree. On a project linked to the platform you are logged in to, or with --app, the platform ships it, with its freezes and approval policies."""
    gates = tuple(skip_gate or ())

    if gates and not (reason or "").strip():
        raise DeployError("--skip-gate needs --reason: why the gate is skipped")

    link = resolve(Path.cwd(), app)

    if link:
        _handed(
            link.deploy(stage, dry_run, version, target, reason, gates),
            "deploy",
            link.server,
            app,
        )
        return

    try:
        results = _tool().deploy(
            target=target,
            dry_run=dry_run,
            stage=stage,
            version=version,
            skip_gates=gates,
        )
    except CIServerMissing as e:
        raise _here(e) from e

    for r in results:
        logger.info(
            "deploy %s ok=%s version=%s url=%s", r.target, r.ok, r.version, r.url
        )

        if not r.ok:
            raise DeployError(r.error or f"{r.target} failed")


def create(
    target: str | None = TARGET,
    stage: str | None = STAGE,
    yes: bool = YES,
    version: str | None = VERSION,
    reason: str | None = REASON,
    app: str | None = ON_APP,
    skip_gate: list[str] | None = SKIP_GATE,
    dry_run: bool = DRY_RUN,
) -> None:
    """Ship a release to the [deploy] target in platform.toml — a tag, never a working tree. A dry run unless --yes. On a project linked to the platform you are logged in to, or with --app, the platform ships it, with its freezes and approval policies."""
    yes = confirmed(yes, dry_run)
    run(target, stage, not yes, version, reason, app, skip_gate)

    if not yes:
        console.print("dry run: run again with --yes to deploy")


ROLLBACK_TO = typer.Argument(None, help="Version to return to (default: previous)")


def rollback(
    to_version: str | None = ROLLBACK_TO,
    target: str | None = TARGET,
    stage: str | None = STAGE,
    reason: str | None = REASON,
    app: str | None = ON_APP,
) -> None:
    """Return the target to a previous version. On a project linked to the platform you are logged in to, or with --app, the platform deploys that earlier release, with its freezes and approval policies."""
    _rollback(to_version, target, stage, reason, app, True)


def rollback_to(
    to_version: str | None = ROLLBACK_TO,
    target: str | None = TARGET,
    stage: str | None = STAGE,
    yes: bool = YES,
    reason: str | None = REASON,
    app: str | None = ON_APP,
    dry_run: bool = DRY_RUN,
) -> None:
    """Return the target to a previous version. On a project linked to the platform you are logged in to, or with --app, a dry run unless --yes: the platform deploys that earlier release, with its freezes and approval policies. Without a link it runs here and needs --yes: there is no dry run here."""
    yes = confirmed(yes, dry_run)
    _rollback(to_version, target, stage, reason, app, yes)


def _rollback(
    to_version: str | None,
    target: str | None,
    stage: str | None,
    reason: str | None,
    app: str | None,
    yes: bool,
) -> None:
    link = resolve(Path.cwd(), app)

    if link:
        _handed(
            link.rollback(to_version, target, stage, not yes, reason),
            "rollback",
            link.server,
            app,
        )

        if not yes:
            console.print("dry run: run again with --yes to roll back")

        return

    if not yes:
        raise DeployError("a rollback here has no dry run: pass --yes to roll back")

    try:
        _tool().rollback(target=target, to_version=to_version, stage=stage)
    except CIServerMissing as e:
        raise _here(e) from e
    except NotImplementedError as e:
        raise DeployError(str(e)) from e
    logger.info("rollback done")


def diagnose(
    target: str | None = TARGET, stage: str | None = STAGE, app: str | None = ON_APP
) -> None:
    """Health, status and URL of the deployed target. On a project linked to the platform you are logged in to, or with --app, as the platform sees it."""
    link = resolve(Path.cwd(), app)

    try:
        results = (
            [d for d in link.diagnose(stage) if target in (None, d.target)]
            if link
            else _tool().diagnose(target=target, stage=stage)
        )
    except CIServerMissing as e:
        raise _here(e) from e
    except NotImplementedError as e:
        raise DeployError(str(e)) from e

    for d in results:
        mark = "[green]ok[/green]" if d.ok else "[red]not ok[/red]"
        console.print(f"[bold]{d.target}[/bold] {mark} {d.status}")

        if d.url:
            console.print(f"  url: {d.url}")

        for k, v in d.details.items():
            console.print(f"  {k}: {v}")


def readiness(
    target: str | None = TARGET,
    stage: str | None = STAGE,
    version: str | None = typer.Option(
        None,
        "--version",
        help="Release to check (tag v<version>); default: the tag HEAD sits on",
    ),
    app: str | None = ON_APP,
) -> None:
    """Whether a release can reach a stage: configuration, manifests, credentials, permissions, the destination's state. Nothing is built or changed. With --app, the readiness the platform recorded for the release, which gates its deploys."""
    if app:
        _hosted_readiness(app_link(app), target, stage, _named_release(version))
        return

    tool = _tool()
    chosen = stage or tool.releaser.context().stage
    checks = tool.check_readiness(chosen, version=version, target=target)
    _print_checks(checks)
    blocking = [c for c in checks if c.blocking]
    _verdict(chosen, len(blocking))

    if blocking:
        raise typer.Exit(1)


def _named_release(version: str | None) -> str:
    if not version:
        raise ActionPlatformError(
            "name the release to check (--version): with --app the platform's recorded readiness of a release is read"
        )

    return version


def _hosted_readiness(
    link: Link, target: str | None, stage: str | None, version: str
) -> None:
    rows: list[ReadinessRow] = link.readiness(version, stage)

    if not rows:
        raise ActionPlatformError(
            f"{link.server} has no readiness of {version} for {link.app.name}"
            + (f" in {stage}" if stage else "")
            + ": the MCP tool releases_recheck queues a check"
        )

    for row in rows:
        _print_checks(
            [c for c in row.checks if target is None or c.target in (None, target)]
        )

        if row.verdict == "ok":
            _verdict(row.stage, 0)
        elif row.verdict == "blocked":
            _verdict(
                row.stage,
                sum(1 for c in row.checks if not c.ok and c.severity != "warning"),
            )
        else:
            console.print(f"[bold]{escape(row.stage)}[/bold]: {escape(row.verdict)}")

    if any(row.verdict != "ok" for row in rows):
        raise typer.Exit(1)


def _print_checks(checks: Sequence[Check | ReadinessCheck]) -> None:
    for c in checks:
        mark = (
            "[green]ok[/green]"
            if c.ok
            else "[yellow]warn[/yellow]"
            if c.severity == "warning"
            else "[red]fail[/red]"
        )
        where = f" [dim]{escape(c.target)}[/dim]" if c.target else ""
        console.print(f"{mark} [bold]{escape(c.id)}[/bold]{where} {escape(c.detail)}")

        if c.fix and not c.ok:
            console.print(f"     fix: {escape(c.fix)}")


def _verdict(stage: str, blocking: int) -> None:
    console.print(
        f"[bold]{escape(stage)}[/bold]: "
        + (
            "[green]deployable[/green]"
            if not blocking
            else f"[red]not deployable[/red] ({blocking} blocking)"
        )
    )


def destroy(
    target: str | None = TARGET,
    stage: str | None = STAGE,
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation"),
    app: str | None = ON_APP,
) -> None:
    """Tear the target down. Irreversible. On a project linked to the platform you are logged in to, or with --app, the platform tears the scope down, with its permissions and freezes."""
    link = resolve(Path.cwd(), app)

    if link:
        link.names_scope(stage)

    if not yes and not typer.confirm("Delete the deployed target?"):
        raise typer.Abort()

    if link:
        answer = link.destroy(target, stage)

        if isinstance(answer, JobQueued):
            queued(answer, "destroy", link.server, app)
        else:
            console.print(
                f"{escape(answer.scope)} torn down on {escape(link.server)}"
                + (f" ({escape(answer.target)})" if answer.target else "")
            )

        return

    try:
        _tool().destroy(target=target, stage=stage)
    except CIServerMissing as e:
        raise _here(e) from e
    except NotImplementedError as e:
        raise DeployError(str(e)) from e
    logger.info("destroy done")


def _remote_app(app: str | None) -> tuple[Remote, ProjectRow, AppRef]:
    remote = Remote.from_credentials()
    wanted = app or Config.from_toml(Path.cwd() / CONFIG_FILE).project_name

    for project in remote.projects():
        for row in project.apps:
            if wanted in (row.registry_id, row.id, row.name):
                return remote, project, row

    raise ActionPlatformError(
        f"no app {wanted!r} on the platform: `action-platform login` and check the name"
    )


def deployments(
    app: str | None = APP,
    sync: bool = SYNC,
    limit: int = LIMIT,
    stage: str | None = SCOPE_FILTER,
    target: str | None = TARGET_FILTER,
) -> None:
    """What arrived at each of the app's targets on the platform, whoever shipped it: the newest deployment of each target and scope, then the latest deployments."""
    remote, project, row = _remote_app(app)
    read = remote.sync_deployments if sync else remote.deployments
    body = read(project.id, row.id, limit=limit, stage=stage, target=target)

    for target_row in body.targets:
        source = target_row.workflow or target_row.job or ""
        console.print(
            f"[bold]{target_row.name}[/bold] {target_row.kind} · {target_row.run_by}{' · ' + source if source else ''}"
        )

        for s in [s for s in body.summary if s.target == target_row.name]:
            status = f"{s.status} (stale)" if s.stale else s.status
            live = f"  live {s.live_version}" if s.live_version else ""
            console.print(f"  {s.stage or '-'}: {s.version}  {status}{live}")

    if body.deployments:
        console.print("[bold]latest deployments[/bold]")

    for d in body.deployments:
        scope = f" {d.stage}" if d.stage else ""
        status = f"{d.status} (stale)" if d.stale else d.status
        console.print(
            f"  {d.target} {d.version}{scope}  {status}  {d.executor}  {d.finished_at or d.started_at or ''}"
        )

    if body.error:
        console.print(f"[yellow]{body.error}[/yellow]")


def record(
    target: str = typer.Argument(
        ..., help="A target name of [deploy] in platform.toml"
    ),
    version: str = typer.Argument(..., help="The release shipped: 1.4.0 or v1.4.0"),
    stage: str | None = STAGE,
    url: str | None = typer.Option(None, "--url", help="Where it can be seen"),
    failed: bool = typer.Option(False, "--failed", help="Record a failed delivery"),
    app: str | None = APP,
) -> None:
    """Record on the platform a deployment made outside it. A deployment always references a release."""
    remote, project, row = _remote_app(app)
    d = remote.record_deployment(
        project.id, row.id, target, version, stage, url, None, not failed
    )
    console.print(f"recorded {d.target} {d.version} {d.status}")


def migrate_name(
    target: str = typer.Argument(
        ..., help="An aws/lambda or aws/amplify target of the app"
    ),
    scope: str = typer.Option(
        ..., "--scope", help="A scope still under ap-<org>-<project>-<app>"
    ),
    app: str | None = APP,
    dry_run: bool = typer.Option(
        True,
        "--dry-run/--migrate",
        help="Show the plan (default); --migrate deploys the new name, checks it and deletes the old resources",
    ),
) -> None:
    """Move a scope's AWS resources to the app's own prefix, without the project: the current release deployed and checked under the new name, recorded, and only then the old resources deleted. Refused while the old resources hold data or own a custom domain."""
    remote, project, row = _remote_app(app)
    move = remote.migrate_name(project.id, row.id, target, scope, dry_run)
    _print_move(move)


def _print_move(move: NameMove) -> None:
    console.print(
        f"[bold]{escape(move.scope)}[/bold] {escape(move.old_prefix)} → {escape(move.new_prefix)}"
    )

    for t in move.targets:
        old = ", ".join(f"{k}: {v}" for k, v in t.old.items())
        console.print(
            f"  {escape(t.target)} {t.kind} {t.version}"
            + (f"  [dim]{escape(old)}[/dim]" if old else "")
            + (f"  {t.url}" if t.url else "")
        )

    if move.dry_run:
        console.print("dry run: run again with --migrate")
    elif move.job and move.status not in (None, "done"):
        console.print(
            f"migration is {move.status}: action-platform admin jobs logs {move.job} --follow"
        )
    else:
        console.print("[green]migrated[/green]: the old resources are deleted")
