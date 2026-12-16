"""Release and operate: release, scopes, readiness, deploy, rollback, diagnose, and what the hosted platform knows of a deploy."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

from pydantic import Field

from action_platform.bootstrap import project as bootstrap_project
from action_platform.core.config import Config
from action_platform.core.exception import ActionPlatformError, DeployError
from action_platform.core.facade import ActionPlatform
from action_platform.core.files import CONFIG_FILE
from action_platform.core.operations import operation
from action_platform.core.scopes import CRITICALITIES, KINDS
from action_platform.mcp import schemas
from action_platform.mcp.annotations import DESTRUCTIVE, REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.params import (
    Component,
    DryRun,
    Level,
    ProjectDir,
    Reason,
    ReleaseDryRun,
    RollbackVersion,
    ScopeName,
    ShipVersion,
    SkipGates,
    Stage,
)
from action_platform.mcp.tools.remote.pending import hide
from action_platform.remote.client import Remote
from action_platform.remote.link import linked


def _tool(project: str | None) -> ActionPlatform:
    return bootstrap_project(Path(project).resolve() if project else None)


def _root(project: str | None) -> Path:
    return Path(project).resolve() if project else Path.cwd()


def _hosted_app(
    remote: Remote, app: str | None, project: str | None
) -> tuple[str, str]:
    """(project id, app id) on the platform for an app id or name, by default the checkout's project name."""
    wanted = app or Config.from_toml(_root(project) / CONFIG_FILE).project_name

    for row in remote.projects():
        for entry in row.apps:
            if wanted in (entry.registry_id, entry.id, entry.name):
                return row.id, entry.id

    raise ActionPlatformError(
        f"no app {wanted!r} on the platform you are logged in to: pass `app` with its id or name"
    )


def register(mcp: Any) -> None:
    @tool(mcp, operation("releases", "create"), annotations=REACHES_OUT)
    def releases_create(
        level: Level = "patch",
        project: ProjectDir = None,
        dry_run: ReleaseDryRun = True,
        component: Component = None,
    ) -> schemas.ReleasePlan | schemas.ReleasePreview | schemas.Pending:
        """Bump version, write CHANGELOG, tag, push and publish a release.

        Defaults to a dry run. Show the user the next version, the changelog
        and `steps`, then call again with dry_run=false to publish. On
        main, master or develop nothing is pushed to the branch: the bump is
        committed on release/X.Y.Z, a pull request is opened, its
        checks are awaited, the host merges it, and the merge commit is
        tagged and published. A branch whose rules need approving reviews is
        refused with the reason. Off main/master the version becomes
        X.Y.Z-rc.N, committed on that branch, and the release is marked
        pre-release.

        On a project linked to the platform the CLI is logged in to (its git
        remote is an app there) the platform cuts it from the checkout's
        branch with its approval policies: a held release answers with
        `approval` and `message` (waiting for approval: <id>), and a platform
        that cannot be reached refuses. Nothing runs on this machine then;
        unlinked projects release here, with no platform rules.

        A deploy starts only when the platform dispatches the target's
        workflow (`workflow_dispatch`, inputs `version` and `registry`) on an
        existing release tag; a workflow triggered by `release: published` or
        `push: tags` starts a deploy by creating a release and breaks the
        rule.
        """
        link = linked(_root(project))

        if link:
            return hide(
                link.release(level, dry_run, component),
                "the platform's web app shows where it stands",
            )

        ctx = _tool(project).release(level=level, dry_run=dry_run, component=component)

        return {
            "current": ctx.current_version,
            "next": ctx.next_version,
            "changelog": ctx.changelog,
            "dry_run": dry_run,
            "steps": ctx.steps,
            "pull_request": ctx.pull_request or None,
            "warnings": ctx.warnings,
        }

    @tool(mcp, operation("scopes", "list"), annotations=READ_ONLY)
    def scopes_list(project: ProjectDir = None) -> schemas.ScopeSpecs:
        """Where this repository's releases are deployed: `[[scopes]]` of platform.toml, each with its kind and criticality (test, low, medium, high, critical). Criticality decides what a scope takes: test and low take candidates, stable and hotfix releases; medium and above take stable and hotfix only. No scopes, no deploy."""
        config = Config.from_toml(_root(project) / CONFIG_FILE)

        return {
            "items": [
                {"name": s.name, "kind": s.kind, "criticality": s.criticality}
                for s in config.scopes
            ],
            "kinds": list(KINDS),
            "criticalities": list(CRITICALITIES),
        }

    @tool(mcp, operation("scopes", "get"), annotations=READ_ONLY)
    def scopes_get(
        name: ScopeName,
        project: ProjectDir = None,
    ) -> schemas.ScopeSpecRow:
        """One scope of this repository from `[[scopes]]` of platform.toml: its name, kind and criticality (test, low, medium, high, critical)."""
        config = Config.from_toml(_root(project) / CONFIG_FILE)
        found = next((s for s in config.scopes if s.name == name), None)

        if found is None:
            raise ActionPlatformError(f"no scope {name!r}: scopes_list shows them")

        return {
            "name": found.name,
            "kind": found.kind,
            "criticality": found.criticality,
        }

    @tool(mcp, operation("deployments", "readiness"), annotations=READ_ONLY)
    def deployments_readiness(
        scope: Annotated[
            str | None,
            Field(
                description="A scope from scopes_list; default comes from the branch (main/master → prod)"
            ),
        ] = None,
        version: Annotated[
            str | None,
            Field(
                description="Release to check (tag v<version>); default: the tag HEAD sits on"
            ),
        ] = None,
        target: Annotated[
            str | None,
            Field(description="Only this [deploy] target; default every one"),
        ] = None,
        project: ProjectDir = None,
    ) -> schemas.ReadinessRow:
        """Whether a release can reach a scope: configuration, manifests, credentials, permissions and the destination's state, each check with id, severity, detail and fix. Nothing is built or changed. verdict `blocked` means deploy will fail there: show the failing checks and their fixes instead of deploying. Call before deployments_create's dry run."""
        tool_ = _tool(project)
        stage = scope or tool_.releaser.context().stage
        checks = tool_.check_readiness(stage, version=version, target=target)
        blocked = any(c.blocking for c in checks)

        return {
            "stage": stage,
            "status": "done",
            "verdict": "blocked" if blocked else "ok",
            "ok": not blocked,
            "checks": [
                {
                    "id": c.id,
                    "ok": c.ok,
                    "detail": c.detail,
                    "level": c.level,
                    "severity": c.severity,
                    "fix": c.fix,
                    "target": c.target,
                }
                for c in checks
            ],
        }

    @tool(mcp, operation("deployments", "record"), annotations=REACHES_OUT)
    def deployments_record(
        target: Annotated[
            str,
            Field(
                description="A deploy target name: [deploy] in platform.toml, deployments_list on the platform"
            ),
        ],
        version: Annotated[
            str, Field(description="The release that was shipped: 1.4.0 or v1.4.0")
        ],
        stage: Annotated[
            str | None, Field(description="The scope the release reached")
        ] = None,
        url: Annotated[
            str | None, Field(description="Where it can be seen, if anywhere")
        ] = None,
        failed: Annotated[
            bool, Field(description="true records a failed delivery")
        ] = False,
        app: Annotated[
            str | None,
            Field(
                description="App id or name on the platform; default this repository's project name"
            ),
        ] = None,
        project: ProjectDir = None,
    ) -> schemas.DeploymentRow:
        """Record on the hosted platform a deployment made outside it — by hand, or by a pipeline the platform does not observe. Needs `action-platform login`. A deployment always references a release: `version` must be a tag."""
        remote = Remote.from_credentials()
        project_id, app_id = _hosted_app(remote, app, project)

        return remote.record_deployment(
            project_id, app_id, target, version, stage, url, None, not failed
        )

    @tool(mcp, operation("deployments", "create"), annotations=REACHES_OUT)
    def deployments_create(
        project: ProjectDir = None,
        stage: Stage = None,
        dry_run: DryRun = True,
        version: ShipVersion = None,
        reason: Reason = None,
        skip_gates: SkipGates = None,
    ) -> list[schemas.DeployResult] | schemas.Pending:
        """Ship a release to the [deploy] target of platform.toml.

        Defaults to a dry run (preflight). The release must exist — cut it
        with `releases_create` first. Needs a deploy provider installed for the
        target; the error says which one is missing.

        On a project linked to the platform the CLI is logged in to (its git
        remote is an app there) the platform ships it, dry run included,
        with its freezes and approval policies: a freeze refuses (code
        `frozen`) unless a hotfix release names a `reason`, which opens an
        approval request; a held deploy answers with `approval` and `message`
        (waiting for approval: <id>); a platform that cannot be reached
        refuses. Nothing runs on this machine then; unlinked projects deploy
        here, with no platform rules.

        A deploy starts only when the platform dispatches the target's
        workflow (`workflow_dispatch`, inputs `version` and `registry`) on an
        existing release tag; a workflow triggered by `release: published` or
        `push: tags` starts a deploy by creating a release and breaks the
        rule.
        """
        gates = tuple(skip_gates or ())

        if gates and not (reason or "").strip():
            raise DeployError("skip_gates needs a reason: why the gate is skipped")

        link = linked(_root(project))

        if link:
            return hide(
                link.deploy(stage, dry_run, version, reason=reason, skip_gates=gates),
                "the platform's web app shows where it stands",
            )

        results = _tool(project).deploy(
            stage=stage, dry_run=dry_run, version=version, skip_gates=gates
        )

        return [
            {
                "target": r.target,
                "ok": r.ok,
                "version": r.version,
                "url": r.url,
                "error": r.error,
                "verified": r.verified,
            }
            for r in results
        ]

    @tool(mcp, operation("deployments", "rollback"), annotations=DESTRUCTIVE)
    def deployments_rollback(
        version: RollbackVersion = None,
        project: ProjectDir = None,
        stage: Stage = None,
        target: Annotated[
            str | None,
            Field(
                description="Only this [deploy] target; default every one. On a linked project, with `stage`, it finds the previous version when none is given"
            ),
        ] = None,
        reason: Reason = None,
        to_version: Annotated[
            str | None, Field(description="Deprecated: use version")
        ] = None,
    ) -> schemas.RolledBack | list[schemas.DeployResult] | schemas.Pending:
        """Return the deployed target to a previous version. Confirm with the user first. On a project linked to the platform the CLI is logged in to (its git remote is an app there) the platform deploys that earlier release with its freezes and approval policies, answering a refusal, or `approval` and `message` (waiting for approval: <id>) when held; a platform that cannot be reached refuses. Nothing runs on this machine then; unlinked projects roll back here, with no platform rules."""
        to_version = version or to_version
        link = linked(_root(project))

        if link:
            return hide(
                link.rollback(to_version, target, stage, reason=reason),
                "the platform's web app shows where it stands",
            )

        _tool(project).rollback(target=target, to_version=to_version, stage=stage)

        return {"rolled_back_to": to_version or "previous"}

    @tool(mcp, operation("apps", "diagnose"), annotations=READ_ONLY)
    def diagnose(
        project: ProjectDir = None, stage: Stage = None
    ) -> list[schemas.Diagnosis]:
        """Health, status and URL of the deployed target."""
        results = _tool(project).diagnose(stage=stage)

        return [
            {
                "target": d.target,
                "ok": d.ok,
                "status": d.status,
                "url": d.url,
                "details": d.details,
            }
            for d in results
        ]
