"""The hub: the skills, plugins and assets an organization publishes. Search reads; publish and install are dry runs until `dry_run=false`."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform.core.exception import ActionPlatformError
from action_platform.core.hub import package as packages, targets as adapters
from action_platform.core.hub.lint import DEFAULT_MINIMUM, Report
from action_platform.core.hub.local import (
    inline,
    kind_of,
    manifest_of,
    plugin_spec,
    reports,
    slug_of,
    verified,
)
from action_platform.core.operations import operation
from action_platform.core.release.versioning import Version
from action_platform.mcp import schemas
from action_platform.mcp.annotations import DESTRUCTIVE, REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import OrgId
from action_platform.plugins.installer import PipInstaller
from action_platform.remote import hub_lookup
from action_platform.remote.client import Remote

Kind = Literal["skill", "plugin", "asset"]


def _summary(name: str, report: Report) -> schemas.HubReport:
    return schemas.HubReport(
        target=name,
        score=report.score,
        band=report.band.value,
        minimum=report.minimum,
        accepted=report.accepted,
        findings=[
            schemas.HubFinding(
                rule=f.rule,
                severity=f.severity.value,
                message=f.message,
                fix=f.fix,
                detail=f.detail,
            )
            for f in report.findings
        ],
    )


def _package(path: str | None, files: dict[str, str] | None) -> dict[str, bytes]:
    if (path is None) == (files is None):
        raise ActionPlatformError("give exactly one of `path` and `files`")

    return packages.read(Path(path).expanduser()) if path else inline(files or {})


def _refusal(found: dict[str, schemas.HubReport]) -> str:
    lines = []

    for name, report in sorted(found.items()):
        for finding in report.findings:
            lines.append(
                f"{name}: {finding.rule}: {finding.message} (fix: {finding.fix})"
            )

    return "the quality gate rejects the package, nothing was sent:\n" + "\n".join(
        lines
    )


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, operation("hub", "search"), annotations=READ_ONLY)
    def hub_search(
        query: Annotated[
            str | None,
            Field(description="Text to find in the slug or the description"),
        ] = None,
        kind: Annotated[
            Kind | None,
            Field(description="Only items of this kind: skill, plugin or asset"),
        ] = None,
        scope: Annotated[
            Literal["organization", "project", "app"] | None,
            Field(description="Only items published at this level"),
        ] = None,
        target: Annotated[
            str | None,
            Field(
                description="Only items whose newest version declares this target, such as claude"
            ),
        ] = None,
        organization: OrgId = None,
    ) -> schemas.HubItems:
        """The hub items the caller reaches, each with its newest version, quality score and the targets it declares. Needs hub.read; items outside the caller's projects are not listed."""
        return remote.hub_items(
            kind=kind, scope=scope, target=target, q=query, organization=organization
        )

    @tool(mcp, operation("hub", "publish"), annotations=REACHES_OUT)
    def hub_publish(
        path: Annotated[
            str | None,
            Field(
                description="A local folder holding the package: SKILL.md, plugin.json or asset.json at its root. Give this or `files`"
            ),
        ] = None,
        files: Annotated[
            dict[str, str] | None,
            Field(
                description="An inline package: relative file path to UTF-8 text, the manifest at the root. Give this or `path`"
            ),
        ] = None,
        version: Annotated[
            str | None,
            Field(
                description="Semantic version to publish; default: the manifest's. It must be above the newest published one"
            ),
        ] = None,
        changelog: Annotated[str, Field(description="What this version changes")] = "",
        targets: Annotated[
            list[str] | None,
            Field(
                description="The targets a skill is checked and published for; default: the ones its frontmatter declares",
            ),
        ] = None,
        project: Annotated[
            str | None,
            Field(
                description="Project id: publish for this project, not the organization"
            ),
        ] = None,
        app: Annotated[
            str | None,
            Field(description="With `project`: app id, publish for this app only"),
        ] = None,
        dry_run: Annotated[
            bool,
            Field(
                description="true lints the package, checks the platform and sends nothing; false publishes it"
            ),
        ] = True,
        organization: OrgId = None,
    ) -> schemas.HubPublishResult:
        """Lint a package with the rules the platform applies on upload and publish it as a new version of its hub item, creating the item the first time (needs hub.publish). The default is a dry run: it reads the platform for the item and its newest version and sends nothing. A package the quality gate rejects, a version not above the newest and a refusal from the platform are errors; none is worked around."""
        package = _package(path, files)
        kind = kind_of(package)
        manifest = manifest_of(kind, package)
        slug = slug_of(manifest, Path(path) if path else None)
        number = version or manifest.get("version")

        if not isinstance(number, str) or not Version.is_valid(number):
            raise ActionPlatformError(
                "no semantic version: set `version` in the manifest or pass `version`"
            )

        existing = hub_lookup.find(remote, slug, kind, project, app, organization)
        previous = None

        if existing:
            previous = hub_lookup.newest(remote.hub_item(existing.id, organization))

        if previous and not Version.parse(previous) < Version.parse(number):
            raise ActionPlatformError(
                f"version {number} must be greater than {previous}"
            )

        declared = list(
            targets or (adapters.declared(package) if kind == "skill" else [])
        )
        found = reports(
            kind, package, declared or None, DEFAULT_MINIMUM, slug, previous
        )
        summaries = {name: _summary(name, report) for name, report in found.items()}

        if not all(report.accepted for report in found.values()):
            raise ActionPlatformError(_refusal(summaries))

        archive = packages.pack(package)
        digest = packages.sha256(archive)
        result = schemas.HubPublishResult(
            dry_run=dry_run,
            slug=slug,
            kind=kind,
            version=number,
            previous=previous,
            item_id=existing.id if existing else None,
            size=len(archive),
            sha256=digest,
            targets=declared,
            reports=[summaries[name] for name in sorted(summaries)],
            message=f"dry run: nothing was sent; call again with dry_run=false to publish {slug} {number}",
        )

        if dry_run:
            return result

        item = existing or remote.hub_create_item(
            {
                "kind": kind,
                "slug": slug,
                "name": str(manifest.get("name") or slug)[:120],
                "description": str(manifest.get("description") or "")[:1024],
                "project_id": project,
                "app_id": app,
            },
            organization,
        )
        published = remote.hub_publish(
            item.id, number, archive, digest, declared, changelog, organization
        )

        return result.model_copy(
            update={
                "item_id": item.id,
                "published": published,
                "message": f"{slug} {published.version.version} published, score {published.version.quality_score}",
            }
        )

    @tool(mcp, operation("hub", "install"), annotations=DESTRUCTIVE)
    def hub_install(
        item: Annotated[str, Field(description="Item id or slug from hub_search")],
        version: Annotated[
            str | None,
            Field(description="Version to install; default: the newest not yanked"),
        ] = None,
        target: Annotated[
            str | None,
            Field(
                description="The tool a skill installs for; default: claude for a skill, local for a plugin or asset"
            ),
        ] = None,
        scope: Annotated[
            Literal["user", "project"],
            Field(
                description="Where a skill goes: user is the home folder, project is the current checkout"
            ),
        ] = "user",
        path: Annotated[
            str | None,
            Field(
                description="Install here instead of the target's folder; an asset needs it"
            ),
        ] = None,
        force: Annotated[
            bool, Field(description="Replace a folder that is already there")
        ] = False,
        dry_run: Annotated[
            bool,
            Field(
                description="true asks the platform for the install plan and writes nothing; false downloads, verifies the sha256 and installs"
            ),
        ] = True,
        organization: OrgId = None,
    ) -> schemas.HubInstallResult:
        """Install a hub item on the machine this server runs on: a skill into its target's folder, a plugin through pip, an asset into `path` (needs hub.read). The default is a dry run: the platform's plan (version, size, sha256, files), the destination and whether it exists, nothing written. With dry_run=false the download must match the planned sha256 or nothing is written; the platform then records the install. A folder already there is replaced only with force."""
        row = hub_lookup.find(remote, item, organization=organization)

        if row is None:
            raise ActionPlatformError(
                f"no hub item {item!r}: hub_search lists them (an id, or a slug of the organization)"
            )

        chosen = target or ("claude" if row.kind == "skill" else "local")
        plan = remote.hub_preview_install(row.id, chosen, version, organization)
        destination = Path(path).expanduser() if path else None

        if destination is None and plan.kind == "skill":
            destination = adapters.get(plan.target).install_path(
                adapters.Scope(scope), plan.slug, Path.cwd()
            )

        if destination is None and plan.kind == "asset":
            raise ActionPlatformError("an asset installs where you say: pass `path`")

        spec = None

        if plan.kind == "plugin":
            manifest = next(
                (
                    v.manifest
                    for v in remote.hub_item(row.id, organization).versions
                    if v.version == plan.version
                ),
                {},
            )
            spec = f"pip install {plugin_spec(manifest)}"

        exists = bool(destination and destination.exists())
        result = schemas.HubInstallResult(
            dry_run=dry_run,
            plan=plan,
            destination=str(destination) if destination else None,
            exists=exists,
            command=spec,
            message=f"dry run: nothing was written; call again with dry_run=false to install {plan.slug} {plan.version}",
        )

        if dry_run:
            return result

        if exists and not force:
            raise ActionPlatformError(
                f"{destination} already exists: pass force=true to replace it"
            )

        download = remote.hub_download(row.id, plan.version, organization)
        files = verified(
            download.content, download.sha256, plan.sha256, plan.slug, plan.version
        )

        if plan.kind == "plugin":
            PipInstaller().install(plugin_spec(manifest_of("plugin", files)))
        elif destination is not None:
            rendered = (
                adapters.render(plan.target, files) if plan.kind == "skill" else files
            )
            packages.install(rendered, destination, force)

        recorded = remote.hub_install(row.id, plan.target, plan.version, organization)

        return result.model_copy(
            update={
                "dry_run": False,
                "plan": recorded,
                "installed": True,
                "message": f"{plan.slug} {plan.version} installed",
            }
        )
