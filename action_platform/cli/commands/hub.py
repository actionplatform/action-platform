"""`action-platform hub <verb>` — the skills, plugins and assets an organization publishes: lint a package here, publish, search, install and export it, yank a version. Verbs that change something are dry runs unless --yes."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from action_platform.cli.apply import DRY_RUN, YES, confirmed
from action_platform.core.exception import ActionPlatformError
from action_platform.core.hub import package as packages, targets
from action_platform.core.hub.lint import DEFAULT_MINIMUM, Report, Severity, lint
from action_platform.core.hub.lint.context import MANIFESTS, Context
from action_platform.core.hub.targets import Scope
from action_platform.core.release.versioning import Version
from action_platform.plugins.installer import PipInstaller
from action_platform.remote.client import Remote
from action_platform.remote.schemas import (
    HubDownload,
    HubInstallPlan,
    HubItem,
    HubItemDetail,
)

console = Console()

app = typer.Typer(
    help="Skills, plugins and assets your organization publishes. lint runs here; publish, install and yank are dry runs unless --yes.",
    no_args_is_help=True,
)

PATH = typer.Argument(
    ..., help="The package folder: SKILL.md, plugin.json or asset.json at its root"
)
TARGETS = typer.Option(
    None,
    "--target",
    "-t",
    help="A target to check, repeatable; default: the ones the package declares",
)
MINIMUM = typer.Option(DEFAULT_MINIMUM, "--minimum", help="The lowest score accepted")


def _kind(package: dict[str, bytes]) -> str:
    for kind, manifest in MANIFESTS.items():
        if manifest in package:
            return kind

    raise ActionPlatformError(
        f"no manifest at the root: expected {', '.join(MANIFESTS.values())}"
    )


def _manifest(kind: str, package: dict[str, bytes]) -> dict:
    return Context.build(kind, package).manifest or {}


def _slug(manifest: dict, folder: Path) -> str:
    name = manifest.get("name")

    return name if isinstance(name, str) and name else folder.resolve().name


def _reports(
    kind: str,
    package: dict[str, bytes],
    chosen: list[str] | None,
    minimum: int,
    slug: str,
    previous: str | None = None,
) -> dict[str, Report]:
    if kind != "skill":
        if chosen:
            raise ActionPlatformError("--target applies to skills only")

        return {kind: lint(kind, package, minimum, slug, previous)}

    return targets.lint_targets(
        package, chosen or None, minimum, slug, previous
    ).targets


def _show(name: str, report: Report) -> None:
    state = "[green]accepted[/green]" if report.accepted else "[red]rejected[/red]"
    console.print(
        f"[bold]{escape(name)}[/bold] score {report.score}/100 "
        f"{escape(report.band.value)} (minimum {report.minimum}) {state}"
    )

    for finding in report.findings:
        hard = finding.severity is Severity.HARD
        mark = "[red]hard[/red]" if hard else f"[yellow]-{finding.weight}[/yellow]"
        detail = f" ({escape(finding.detail)})" if finding.detail else ""
        console.print(
            f"  {mark} {escape(finding.rule)}: {escape(finding.message)}{detail}"
        )
        console.print(f"       fix: {escape(finding.fix)}")


def _check(reports: dict[str, Report]) -> bool:
    for name, report in sorted(reports.items()):
        _show(name, report)

    return all(report.accepted for report in reports.values())


@app.command("lint")
def lint_(
    path: Path = PATH,
    target: list[str] | None = TARGETS,
    minimum: int = MINIMUM,
) -> None:
    """Score a package with the rules the platform applies on upload; exits 1 when it would be rejected."""
    package = packages.read(path)
    kind = _kind(package)
    slug = _slug(_manifest(kind, package), path)

    if not _check(_reports(kind, package, target, minimum, slug)):
        raise typer.Exit(1)


def _remote() -> Remote:
    return Remote.from_credentials()


def _find(
    remote: Remote,
    ref: str,
    kind: str | None = None,
    project: str | None = None,
    app_: str | None = None,
) -> HubItem | None:
    """The item `ref` names: an id, or a slug at the scope of `project` and `app_`."""
    rows = remote.hub_items(kind=kind).items
    by_id = [row for row in rows if row.id == ref]

    if by_id:
        return by_id[0]

    same = [
        row
        for row in rows
        if row.slug == ref and row.project_id == project and row.app_id == app_
    ]

    return same[0] if same else None


def _newest(detail: HubItemDetail) -> str | None:
    found = [
        Version.parse(row.version)
        for row in detail.versions
        if Version.is_valid(row.version)
    ]

    return str(max(found)) if found else None


def _known(
    remote: Remote | None,
    slug: str,
    kind: str,
    project: str | None,
    app_: str | None,
    strict: bool,
) -> tuple[HubItem | None, str | None]:
    """The item already published under `slug` and its newest version; a dry run that cannot reach the platform goes on without them."""
    try:
        remote = remote or _remote()
        item = _find(remote, slug, kind, project, app_)

        return item, _newest(remote.hub_item(item.id)) if item else None
    except ActionPlatformError as error:
        if strict:
            raise

        console.print(f"[dim]platform check skipped: {escape(str(error))}[/dim]")

        return None, None


@app.command("publish")
def publish(
    path: Path = PATH,
    target: list[str] | None = TARGETS,
    version: str | None = typer.Option(
        None, "--version", help="The version to publish; default: the manifest's"
    ),
    changelog: str = typer.Option("", "--changelog", help="What this version changes"),
    project: str | None = typer.Option(
        None, "--project", help="Publish for one project (id), not the organization"
    ),
    app_: str | None = typer.Option(
        None, "--app", help="With --project: publish for one app (id)"
    ),
    yes: bool = YES,
    dry_run: bool = DRY_RUN,
) -> None:
    """Lint a package, then publish it as a new version; a dry run lints and checks the platform, and sends nothing."""
    go = confirmed(yes, dry_run)
    package = packages.read(path)
    kind = _kind(package)
    manifest = _manifest(kind, package)
    slug = _slug(manifest, path)
    number = version or manifest.get("version")

    if not isinstance(number, str) or not Version.is_valid(number):
        raise ActionPlatformError(
            "no semantic version: set `version` in the manifest or pass --version"
        )

    remote = _remote() if go else None
    existing, previous = _known(remote, slug, kind, project, app_, go)

    if previous and not Version.parse(previous) < Version.parse(number):
        raise ActionPlatformError(f"version {number} must be greater than {previous}")

    declared = list(target or (targets.declared(package) if kind == "skill" else []))
    reports = _reports(kind, package, declared or None, DEFAULT_MINIMUM, slug, previous)

    if not _check(reports):
        console.print("[red]rejected[/red]: nothing to publish")

        raise typer.Exit(1)

    archive = packages.pack(package)
    digest = packages.sha256(archive)
    where = f"item {existing.id}" if existing else "a new item"
    console.print(
        f"publish [bold]{escape(slug)}[/bold] {escape(number)} ({kind}, "
        f"{len(archive)} bytes, sha256 {digest[:12]}) to {where}"
    )

    if not go:
        console.print("dry run: nothing was sent; pass --yes to publish")

        return

    remote = remote or _remote()
    item = existing or remote.hub_create_item(
        {
            "kind": kind,
            "slug": slug,
            "name": str(manifest.get("name") or slug)[:120],
            "description": str(manifest.get("description") or "")[:1024],
            "project_id": project,
            "app_id": app_,
        }
    )
    published = remote.hub_publish(
        item.id, number, archive, digest, declared, changelog
    )
    console.print(
        f"[green]ok[/green] {escape(slug)} {escape(published.version.version)} "
        f"published, score {published.version.quality_score}"
    )


def _item(remote: Remote, ref: str) -> HubItem:
    row = _find(remote, ref)

    if row is None:
        raise ActionPlatformError(
            f"no hub item {ref!r} (an id, or a slug of the organization)"
        )

    return row


@app.command("search")
def search(
    q: str | None = typer.Option(
        None, "--query", "-q", help="Text in the slug or description"
    ),
    kind: str | None = typer.Option(None, "--kind", help="skill, plugin or asset"),
    scope: str | None = typer.Option(
        None, "--scope", help="organization, project or app"
    ),
    target: str | None = typer.Option(
        None,
        "--target",
        "-t",
        help="Only items whose newest version declares this target",
    ),
) -> None:
    """The items you can reach, with their newest version and score."""
    rows = _remote().hub_items(kind=kind, scope=scope, target=target, q=q).items

    if not rows:
        console.print("no items")

        return

    table = Table(box=None, pad_edge=False)

    for column in (
        "slug",
        "kind",
        "scope",
        "latest",
        "score",
        "targets",
        "description",
    ):
        table.add_column(column)

    for row in rows:
        table.add_row(
            row.slug,
            row.kind,
            row.scope,
            row.latest or "",
            "" if row.quality_score is None else str(row.quality_score),
            ",".join(row.targets),
            row.description,
        )

    console.print(table)


@app.command("info")
def info(
    item: str = typer.Argument(..., help="An item id or slug"),
) -> None:
    """One item and its versions: score, size, sha256, yanked."""
    remote = _remote()
    detail = remote.hub_item(_item(remote, item).id)

    console.print(
        f"[bold]{escape(detail.slug)}[/bold] {detail.kind} — {escape(detail.name)}"
    )
    console.print(f"  id        {detail.id}")
    console.print(f"  scope     {detail.scope}")
    console.print(f"  latest    {detail.latest or 'none'}")
    console.print(f"  targets   {', '.join(detail.targets) or 'any'}")

    if detail.description:
        console.print(f"  about     {escape(detail.description)}")

    for row in detail.versions:
        score = "" if row.quality_score is None else f" score {row.quality_score}"
        status = " [red]yanked[/red]" if row.yanked_at else ""
        console.print(
            f"  [bold]{escape(row.version)}[/bold]{score} {row.size} bytes "
            f"sha256 {row.sha256}{status}",
            soft_wrap=True,
        )


def _verified(download: HubDownload, plan: HubInstallPlan) -> dict[str, bytes]:
    """The files of a download whose sha256 is the one the platform planned and the one it sent; anything else is refused."""
    actual = packages.sha256(download.content)

    if actual != plan.sha256 or (download.sha256 and download.sha256 != actual):
        raise ActionPlatformError(
            f"sha256 mismatch for {plan.slug} {plan.version}: planned {plan.sha256}, "
            f"received {actual}; nothing was written"
        )

    return packages.unpack(download.content)


def _destination(plan: HubInstallPlan, scope: Scope, path: Path | None) -> Path | None:
    """Where the item lands: `path` when given; a skill's target folder; a plugin goes through pip, so nowhere."""
    if path is not None:
        return path

    if plan.kind == "skill":
        return targets.get(plan.target).install_path(scope, plan.slug, Path.cwd())

    if plan.kind == "asset":
        raise ActionPlatformError("an asset installs where you say: pass --path")

    return None


def _plugin_spec(manifest: dict) -> str:
    pypi = manifest.get("pypi")
    version = manifest.get("version")

    if not isinstance(pypi, str) or not pypi:
        raise ActionPlatformError("the plugin manifest names no PyPI package")

    return f"{pypi}=={version}" if isinstance(version, str) and version else pypi


@app.command("install")
def install(
    item: str = typer.Argument(..., help="An item id or slug"),
    version: str | None = typer.Option(
        None, "--version", help="Default: the newest not yanked"
    ),
    target: str | None = typer.Option(
        None,
        "--target",
        "-t",
        help="The tool a skill installs for; default: claude (local for a plugin or asset)",
    ),
    scope: Scope = typer.Option(
        Scope.USER, "--scope", help="user: your home folder; project: this checkout"
    ),
    path: Path | None = typer.Option(
        None,
        "--path",
        help="Install here instead of the target's folder; an asset needs it",
    ),
    force: bool = typer.Option(
        False, "--force", help="Replace a folder that is already there"
    ),
    yes: bool = YES,
    dry_run: bool = DRY_RUN,
) -> None:
    """Install an item: a skill into its target's folder, a plugin through pip, an asset into --path. A dry run prints the plan and writes nothing."""
    go = confirmed(yes, dry_run)
    remote = _remote()
    row = _item(remote, item)
    chosen = target or ("claude" if row.kind == "skill" else "local")
    plan = remote.hub_preview_install(row.id, chosen, version)
    destination = _destination(plan, scope, path)
    manifest = {}

    if row.kind == "plugin":
        manifest = next(
            (
                v.manifest
                for v in remote.hub_item(row.id).versions
                if v.version == plan.version
            ),
            {},
        )

    console.print(
        f"install [bold]{escape(plan.slug)}[/bold] {escape(plan.version)} ({plan.kind}, "
        f"{plan.size} bytes, sha256 {plan.sha256[:12]}) for {escape(plan.target)}"
    )

    if destination is not None:
        replaced = " (replaces what is there)" if destination.exists() and force else ""
        console.print(f"  to {escape(str(destination))}{replaced}")

        if destination.exists() and not force:
            console.print(
                "  [yellow]already exists: pass --force to replace it[/yellow]"
            )
    else:
        console.print(f"  pip install {escape(_plugin_spec(manifest))}")

    for name in plan.files:
        console.print(f"  {escape(name)}")

    if not go:
        console.print("dry run: nothing was written; pass --yes to install")

        return

    files = _verified(remote.hub_download(row.id, plan.version), plan)

    if plan.kind == "plugin":
        PipInstaller().install(_plugin_spec(_manifest("plugin", files)))
    elif destination is not None:
        rendered = targets.render(plan.target, files) if plan.kind == "skill" else files
        packages.install(rendered, destination, force)

    remote.hub_install(row.id, plan.target, plan.version)
    console.print(
        f"[green]ok[/green] {escape(plan.slug)} {escape(plan.version)} installed"
    )


@app.command("export")
def export(
    item: str = typer.Argument(..., help="An item id or slug"),
    target: str = typer.Option(..., "--target", "-t", help="The target to render for"),
    version: str | None = typer.Option(
        None, "--version", help="Default: the newest not yanked"
    ),
    out: Path | None = typer.Option(
        None, "--out", help="A folder, or a .zip file; default: ./<slug>-<target>"
    ),
    force: bool = typer.Option(False, "--force", help="Replace what is at --out"),
) -> None:
    """Render a skill for a target and write the result to --out, for targets with no folder to install into. It records no install."""
    remote = _remote()
    row = _item(remote, item)

    if row.kind != "skill":
        raise ActionPlatformError("only a skill is rendered for a target")

    plan = remote.hub_preview_install(row.id, target, version)
    files = _verified(remote.hub_download(row.id, plan.version), plan)
    rendered = targets.render(target, files)
    destination = out or Path(f"{plan.slug}-{target}")

    if destination.suffix == ".zip":
        if destination.exists() and not force:
            raise ActionPlatformError(f"{destination} already exists: pass --force")

        destination.write_bytes(packages.pack(rendered))
    else:
        packages.install(rendered, destination, force)

    console.print(
        f"[green]ok[/green] {escape(plan.slug)} {escape(plan.version)} for "
        f"{escape(target)} written to {escape(str(destination))}"
    )


@app.command("yank")
def yank(
    item: str = typer.Argument(..., help="An item id or slug"),
    version: str = typer.Argument(..., help="The version to withdraw"),
    yes: bool = YES,
    dry_run: bool = DRY_RUN,
) -> None:
    """Withdraw a version: it stays downloadable but is no longer installed by default. A dry run only says what would be yanked."""
    go = confirmed(yes, dry_run)
    remote = _remote()
    row = _item(remote, item)
    known = {v.version: v for v in remote.hub_item(row.id).versions}

    if version not in known:
        raise ActionPlatformError(f"{row.slug} has no version {version}")

    if known[version].yanked_at:
        console.print(f"{escape(row.slug)} {escape(version)} is already yanked")

        return

    console.print(f"yank [bold]{escape(row.slug)}[/bold] {escape(version)}")

    if not go:
        console.print("dry run: nothing was yanked; pass --yes to yank")

        return

    remote.hub_yank(row.id, version)
    console.print(f"[green]ok[/green] {escape(row.slug)} {escape(version)} yanked")
