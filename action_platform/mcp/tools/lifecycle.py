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
from action_platform.remote.client import Remote
from action_platform.remote.link import linked

ProjectDir = Annotated[
    str | None, Field(description="Project directory; default is the cwd.")
]
Stage = Annotated[
    str | None,
    Field(
        description="dev or prod; default comes from the branch (main/master → prod)."
    ),
]
Reason = Annotated[
    str | None,
    Field(
        description="Why it ships now. On a linked project the platform's approvers read it; a hotfix release deployed during a freeze needs one, and it opens an approval request"
    ),
]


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
        level: Annotated[
            str, Field(description="patch, minor, major or X.Y.Z")
        ] = "patch",
        project: ProjectDir = None,
        dry_run: Annotated[
            bool, Field(description="true only computes the next version and changelog")
        ] = True,
        component: Annotated[
            str | None,
            Field(
                description="A [components.<name>] of platform.toml, e.g. web; default the repository"
            ),
        ] = None,
    ) -> schemas.ReleasePlan | schemas.ReleasePreview | schemas.JobQueued:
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
        """
        link = linked(_root(project))

        if link:
            return link.release(level, dry_run, component)

        ctx = _tool(project).release(level=level, dry_run=dry_run, component=component)

        return {
            "current": ctx.current_version,
            "next": ctx.next_version,
            "changelog": ctx.changelog,
            "dry_run": dry_run,
            "steps": ctx.steps,
            "pull_request": ctx.pull_request or None,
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
        name: Annotated[str, Field(description="A scope name from scopes_list")],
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

    @tool(mcp, annotations=READ_ONLY)
    def job_logs(
        job_id: Annotated[
            str,
            Field(description="A job id the hosted platform answered with"),
        ],
        after: Annotated[
            int,
            Field(
                ge=0,
                description="Lines already read: pass the `next` of the previous answer to get only new ones",
            ),
        ] = 0,
    ) -> schemas.JobLogs:
        """What the hosted platform's worker wrote while running a job — a deploy, a release, a readiness check — from line `after` on. Needs `action-platform login`. `finished` false means more may come: call again with after=next."""
        return Remote.from_credentials().job_logs(job_id, after=after)

    @tool(mcp, operation("deployments", "record"), annotations=REACHES_OUT)
    def deployments_record(
        target: Annotated[
            str, Field(description="A target name of [deploy] in platform.toml")
        ],
        version: Annotated[
            str, Field(description="The release that was shipped: 1.4.0 or v1.4.0")
        ],
        stage: Annotated[str | None, Field(description="The scope it reached")] = None,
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
        dry_run: Annotated[bool, Field(description="true runs preflight only")] = True,
        version: Annotated[
            str | None,
            Field(
                description="Release to ship (its tag v<version>); default: the tag HEAD sits on. A deploy never ships an untagged tree"
            ),
        ] = None,
        reason: Reason = None,
        skip_gates: Annotated[
            list[str] | None,
            Field(
                description="Gates of the target's workflow to skip (names from `gates` in its [[deploy.targets]]), sent as the skip_gates input; needs a reason, and on the platform project.manage"
            ),
        ] = None,
    ) -> list[schemas.DeployResult] | schemas.JobQueued:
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
        """
        gates = tuple(skip_gates or ())

        if gates and not (reason or "").strip():
            raise DeployError("skip_gates needs a reason: why the gate is skipped")

        link = linked(_root(project))

        if link:
            return link.deploy(stage, dry_run, version, reason=reason, skip_gates=gates)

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
        to_version: Annotated[
            str | None,
            Field(description="Version to return to; default is the previous one"),
        ] = None,
        project: ProjectDir = None,
        stage: Stage = None,
        target: Annotated[
            str | None,
            Field(
                description="Only this [deploy] target; default every one. On a linked project, with `stage`, it finds the previous version when none is given"
            ),
        ] = None,
        reason: Reason = None,
    ) -> schemas.RolledBack | list[schemas.DeployResult] | schemas.JobQueued:
        """Return the deployed target to a previous version. Confirm with the user first. On a project linked to the platform the CLI is logged in to (its git remote is an app there) the platform deploys that earlier release with its freezes and approval policies, answering a refusal, or `approval` and `message` (waiting for approval: <id>) when held; a platform that cannot be reached refuses. Nothing runs on this machine then; unlinked projects roll back here, with no platform rules."""
        link = linked(_root(project))

        if link:
            return link.rollback(to_version, target, stage, reason=reason)

        _tool(project).rollback(target=target, to_version=to_version, stage=stage)

        return {"rolled_back_to": to_version or "previous"}

    @tool(
        mcp, operation("apps", "diagnose"), aliases=("diagnose",), annotations=READ_ONLY
    )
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
