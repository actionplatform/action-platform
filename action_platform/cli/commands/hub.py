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
from action_platform.core.release.versioning import Version
from action_platform.remote.client import Remote
from action_platform.remote.schemas import HubItem, HubItemDetail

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
