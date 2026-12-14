"""Scopes, readiness, deployments, diagnosis and what an app's deployments recorded."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform.core.operations import operation, shown
from action_platform.core.release.tags import normalize_tag
from action_platform.mcp import schemas
from action_platform.mcp.annotations import DESTRUCTIVE, REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import AppId, app_in_project, org_of
from action_platform.mcp.tools.remote.pending import followed, hide
from action_platform.remote import deployments as lookup, scopes as scope_lookup
from action_platform.remote.client import Remote
from action_platform.remote.link import previous_release

WAIT_SECONDS = 900
Criticality = Literal["test", "low", "medium", "high", "critical"]
ScopeKind = Literal["web", "job", "worker", "static", "library"]
ScopeName = Annotated[str, Field(description="A scope name from scopes_list")]
Deployment = Annotated[
    str | None,
    Field(
        description="A deployment id from deployments_list; default: the app's latest deployment"
    ),
]
Tag = Annotated[
    str,
    Field(
        description="The release as releases_list shows it: v1.4.0, web/v1.4.0; a bare 1.4.0 means v1.4.0"
    ),
]


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, operation("scopes", "list"), annotations=READ_ONLY)
    def scopes_list(id: AppId) -> schemas.Scopes:
        """Where the app's releases are deployed: each scope with its kind and its criticality (test, low, medium, high, critical). Criticality decides what a scope takes: test and low take candidates, stable and hotfix releases; medium and above take stable and hotfix only. A deploy always names a scope; an app without scopes does not deploy."""
        project, app = app_in_project(remote, id)

        return remote.scopes(project.id, app.id, org_of(project))

    @tool(mcp, operation("scopes", "get"), annotations=READ_ONLY)
    def scopes_get(id: AppId, name: ScopeName) -> schemas.ScopeRow:
        """One scope of the app: its name, kind and criticality (test, low, medium, high, critical)."""
        project, app = app_in_project(remote, id)

        return scope_lookup.find(
            remote.scopes(project.id, app.id, org_of(project)).items, name
        )

    @tool(mcp, operation("scopes", "update"), annotations=REACHES_OUT)
    def scopes_update(
        id: AppId,
        name: ScopeName,
        criticality: Annotated[
            Criticality | None,
            Field(description="New criticality: test, low, medium, high or critical"),
        ] = None,
        kind: Annotated[
            ScopeKind | None,
            Field(description="New kind: web, job, worker, static or library"),
        ] = None,
    ) -> schemas.Scopes | schemas.ApprovalHeld:
        """Change a scope's criticality or kind; what is not given stays. Changing the criticality needs project.manage, the kind alone app.release. Raising the criticality narrows what the scope takes (medium and above refuse candidates). Show the change and ask first. When the approval policy holds it, nothing changes yet: the answer is `approval` and `message` (waiting for approval: <id>), and it happens once the people the policy names approve it (deployments_approvals, deployments_decide)."""
        project, app = app_in_project(remote, id)
        organization = org_of(project)
        current = scope_lookup.find(
            remote.scopes(project.id, app.id, organization).items, name
        )

        return remote.update_scope(
            project.id,
            app.id,
            name,
            {
                "name": name,
                "kind": kind or current.kind,
                "criticality": criticality or current.criticality,
            },
            organization,
        )

    @tool(mcp, operation("scopes", "delete"), annotations=DESTRUCTIVE)
    def scopes_delete(
        id: AppId, name: ScopeName
    ) -> schemas.Scopes | schemas.ApprovalHeld:
        """Delete a scope, so deployments_create no longer accepts it; refused while a deploy to it is running. Needs project.manage. Ask first. When the approval policy holds it, nothing changes yet: the answer is `approval` and `message` (waiting for approval: <id>), and it happens once the people the policy names approve it (deployments_approvals, deployments_decide)."""
        project, app = app_in_project(remote, id)

        return remote.delete_scope(project.id, app.id, name, org_of(project))

    @tool(mcp, operation("releases", "readiness"), annotations=READ_ONLY)
    def releases_readiness(
        id: AppId,
        tag: Tag,
        scope: Annotated[
            str | None, Field(description="Only this scope; default every scope")
        ] = None,
    ) -> list[schemas.ReadinessRow]:
        """Whether a release can reach each scope, as the release page shows it: per scope a verdict (ok, blocked, pending) and the checks with id, severity, detail and fix. A blocked verdict makes deployments_create refuse that scope. No row for a scope means it was never checked: releases_recheck queues the check. Call before deployments_create's dry run."""
        project, app = app_in_project(remote, id)
        rows = remote.readiness(project.id, app.id, normalize_tag(tag), org_of(project))

        return [row for row in rows if scope is None or row.stage == scope]

    @tool(
        mcp,
        operation("releases", "prompt"),
        aliases=("readiness_fix_prompt", "releases_fix"),
        annotations=READ_ONLY,
    )
    def readiness_fix_prompt(
        id: AppId,
        tag: Tag,
        scope: Annotated[
            str | None,
            Field(
                description="Only this scope; default every scope with a failed check"
            ),
        ] = None,
    ) -> str:
        """The Markdown brief that makes any coding agent unblock a release: per scope the failed checks (and warnings) with id, detail and the fix the check reports, what each kind of fix needs, the platform tools that apply it, the git-flow rules when the fix is a repository change, and how to re-run readiness (releases_recheck, then releases_readiness). Same data as the release page's readiness; paste it into any agent terminal or follow it yourself."""
        project, app = app_in_project(remote, id)

        return remote.readiness_fix_prompt(
            project.id, app.id, normalize_tag(tag), scope, org_of(project)
        )

    @tool(
        mcp,
        operation("releases", "recheck"),
        aliases=("recheck_readiness",),
        annotations=REACHES_OUT,
    )
    def recheck_readiness(
        id: AppId,
        tag: Tag,
        scope: Annotated[
            str | None, Field(description="Only this scope; default every scope")
        ] = None,
    ) -> list[schemas.ReadinessRow] | schemas.Pending:
        """Run a new readiness check of a release on the worker (needs app.release): configuration, manifests, credentials, permissions and the destination's state, nothing built or changed. It waits for the check and answers the release's readiness, as releases_readiness does; one still running after 15 minutes answers its `status`, and releases_readiness shows the result once it ends."""
        project, app = app_in_project(remote, id)
        queued = remote.check_readiness(
            project.id, app.id, normalize_tag(tag), scope, org_of(project)
        )
        done = followed(remote, queued.jobs, "releases_readiness shows the result")

        if isinstance(done, schemas.Pending):
            return done

        rows = remote.readiness(project.id, app.id, normalize_tag(tag), org_of(project))

        return [row for row in rows if scope is None or row.stage == scope]

    @tool(mcp, operation("scopes", "create"), annotations=REACHES_OUT)
    def scopes_create(
        id: AppId,
        name: Annotated[
            str,
            Field(description="Unique within the app: staging, prod-eu, nightly-jobs"),
        ],
        criticality: Annotated[
            str, Field(description="test | low | medium | high | critical")
        ] = "low",
        kind: Annotated[
            ScopeKind | None,
            Field(description="Default: the kind of the app's project type"),
        ] = None,
    ) -> schemas.Scopes | schemas.ApprovalHeld:
        """Create a scope for the app (needs project.manage). Show the user what will exist before calling. When the approval policy holds it, nothing changes yet: the answer is `approval` and `message` (waiting for approval: <id>), and it happens once the people the policy names approve it (deployments_approvals, deployments_decide)."""
        project, app = app_in_project(remote, id)
        body = {"name": name, "criticality": criticality}

        if kind:
            body["kind"] = kind

        return remote.create_scope(project.id, app.id, body, org_of(project))

    @tool(mcp, operation("deployments", "create"), annotations=REACHES_OUT)
    def deployments_create(
        id: AppId,
        stage: Annotated[
            str | None,
            Field(
                description="The scope to deploy to (scopes_list); default from the branch: prod on main, dev elsewhere"
            ),
        ] = None,
        dry_run: Annotated[bool, Field(description="true runs preflight only")] = True,
        version: Annotated[
            str | None,
            Field(
                description="Release to ship (tag v<version>); default: the tag the app's checkout sits on. A deploy never ships an untagged tree"
            ),
        ] = None,
        background: Annotated[
            bool,
            Field(
                description="With dry_run=false: answer `queued` at once instead of waiting for the deployment to end; deployments_wait follows it"
            ),
        ] = False,
        reason: Annotated[
            str | None,
            Field(
                description="Why it ships now. Required with dry_run=false for a hotfix release (cut from a hotfix/* branch) deployed during a freeze: it opens an approval request and the approvers read this. Required with skip_gates, and kept on the deployment"
            ),
        ] = None,
        skip_gates: Annotated[
            list[str] | None,
            Field(
                description="Gates of the target's workflow to skip (names from `gates` in its [[deploy.targets]], e.g. integration): sent to the workflow as the skip_gates input. Needs a reason and project.manage (owner, admin or the project team's maintainer); recorded on the deployment"
            ),
        ] = None,
    ) -> list[schemas.DeployResult] | schemas.Pending:
        """Ship a release to one of the app's scopes. Defaults to preflight; call again with dry_run=false to deploy. Cut the release first (`releases_create`) when none exists; the scope's criticality decides whether the release may go there, and, when `version` is given, a release whose readiness for the scope is blocked is refused (releases_readiness says why). A deploy always runs on the platform's worker: without background the tool follows it and answers with the results, or with its `status` when it still runs after 15 minutes; with background=true it answers `queued` at once. deployments_status, deployments_logs and deployments_wait follow the deployment. When the scope's approval policy holds the deploy, it answers at once with `approval` and `message` (waiting for approval: <id>): nothing ships until the people the policy names approve it (deployments_approvals, deployments_decide). While a freeze holds the scope the deploy answers 409 (code `frozen`), forced or not: only a hotfix release (cut from a hotfix/* branch) passes, and deploying it with dry_run=false and a `reason` opens an approval request from the deploy policy of the scope's criticality instead of shipping. A failed dispatched target's `failure` says `gate` when only a declared gate failed (the outside check its workflow runs) and `package` when another job did."""
        gates = tuple(skip_gates or ())

        if background and not dry_run:
            return hide(
                remote.deploy_later(
                    id, stage, version, reason=reason, skip_gates=gates
                ),
                "deployments_status shows it once it starts",
            )

        return hide(
            remote.deploy(id, stage, dry_run, version, reason=reason, skip_gates=gates),
            "deployments_wait follows it",
        )

    @tool(mcp, operation("deployments", "rollback"), annotations=DESTRUCTIVE)
    def deployments_rollback(
        id: AppId,
        target: Annotated[
            str,
            Field(description="The deploy target to roll back, from deployments_list"),
        ],
        stage: Annotated[
            str, Field(description="The scope to roll back in (scopes_list)")
        ],
        version: Annotated[
            Tag | None,
            Field(
                description="The earlier release to put back; default the newest one the target ran successfully in the scope before the current one"
            ),
        ] = None,
        dry_run: Annotated[bool, Field(description="true runs preflight only")] = True,
        background: Annotated[
            bool,
            Field(
                description="With dry_run=false: answer `queued` at once instead of waiting for the deployment to end; deployments_wait follows it"
            ),
        ] = False,
        reason: Annotated[
            str | None,
            Field(
                description="Why it ships now. Required with dry_run=false for a hotfix release (cut from a hotfix/* branch) deployed during a freeze: it opens an approval request and the approvers read this"
            ),
        ] = None,
    ) -> list[schemas.DeployResult] | schemas.Pending:
        """Return one deploy target in one scope to an earlier release: a deploy of that existing tag to that target alone, so the other targets of the scope keep what they run. It goes through the platform's deploy path, so it needs what a deploy needs (app.release and a release-scoped token), is refused when the release's readiness for the scope is blocked or the scope's criticality refuses it, runs on the worker and is recorded and audited like any deploy. When the organization's rollback policy holds it, it answers with `approval` (waiting for approval: <id>) and ships once approved. Defaults to preflight; show it, then call again with dry_run=false."""
        if version is None:
            project, app = app_in_project(remote, id)
            version = previous_release(
                remote.deployments(project.id, app.id).deployments, target, stage
            )

        tag = normalize_tag(version)

        if background and not dry_run:
            return hide(
                remote.deploy_later(id, stage, tag, target, reason),
                "deployments_status shows it once it starts",
            )

        return hide(
            remote.deploy(id, stage, dry_run, tag, target=target, reason=reason),
            "deployments_wait follows it",
        )

    @tool(
        mcp,
        operation("deployments", "migrate"),
        aliases=("migrate_name",),
        annotations=DESTRUCTIVE,
    )
    def migrate_name(
        id: AppId,
        target: Annotated[
            str,
            Field(
                description="An aws/lambda or aws/amplify target from deployments_list"
            ),
        ],
        scope: Annotated[
            str,
            Field(
                description="A scope whose AWS resources still carry ap-<org>-<project>-<app>"
            ),
        ],
        dry_run: Annotated[
            bool, Field(description="true answers the plan and changes nothing")
        ] = True,
    ) -> schemas.NameMove:
        """Move a scope's AWS resources from the old name `ap-<org>-<project>-<app>` to the app's own prefix, without the project, as a rollout: every aws/lambda and aws/amplify target serving the scope gets its current release deployed under the new name, its health checked, and that deployment recorded as the URL the platform keeps for the target and scope; only after all of that succeeded are the old resources deleted, and the scope uses the new name from then on. Refused, with the reason, for a scope already on the new name when a custom domain belongs to the old resources, and when they hold data (a DynamoDB table, S3 bucket, SQS queue, Kinesis stream, RDS, EFS or ElastiCache resource, or a nested stack); a failed deploy or health check leaves the old resources serving. Defaults to a dry run that answers the plan (the old and new prefix, each target's release and old resources); show it and ask, then call again with dry_run=false, which runs on the worker (followed here) and is recorded as a deployment. Needs app.release."""
        project, app = app_in_project(remote, id)

        return remote.migrate_name(project.id, app.id, target, scope, dry_run)

    @tool(
        mcp, operation("apps", "diagnose"), aliases=("diagnose",), annotations=READ_ONLY
    )
    def diagnose(
        id: AppId,
        stage: Annotated[
            str | None,
            Field(description="The deploy scope to check; default follows the branch"),
        ] = None,
    ) -> list[schemas.Diagnosis]:
        """Health, status and URL of what is deployed."""
        return remote.diagnose(id, stage)

    @tool(mcp, operation("deployments", "list"), annotations=READ_ONLY)
    def deployments_list(
        id: AppId,
        sync: Annotated[
            bool,
            Field(
                description="true asks the observed pipelines (GitHub Actions, Jenkins) for new runs and verifies versions at their destinations first"
            ),
        ] = False,
        limit: Annotated[
            int,
            Field(
                ge=1,
                le=200,
                description="How many of the latest deployments `deployments` lists",
            ),
        ] = 10,
        stage: Annotated[
            str | None, Field(description="Only the deployments of this scope")
        ] = None,
        target: Annotated[
            str | None, Field(description="Only the deployments of this target")
        ] = None,
    ) -> schemas.Deployments:
        """The app's deploy targets — where releases go and who ships them — and what arrived at each, whoever executed it: the platform's worker, a workflow, a Jenkins job or a person. `verified` means the version was found at the destination; `stale` marks a deployment still queued or running past its target's `stale_after` minutes (60 by default), which the observed pipeline most likely finished: read it again with sync=true. The worker reads the observed pipelines again every minute while one of their deployments is queued or running. `summary` holds, per target and scope, its newest deployment and `live_version`, the release that last shipped there; `deployments` the latest `limit` deployments (10 by default), newest first, of `stage` and `target` when named."""
        project, app = app_in_project(remote, id)
        read = remote.sync_deployments if sync else remote.deployments

        return read(project.id, app.id, limit=limit, stage=stage, target=target)

    @tool(mcp, operation("deployments", "get"), annotations=READ_ONLY)
    def deployments_get(
        id: AppId, deployment: Deployment = None
    ) -> schemas.DeploymentRow:
        """One deployment of the app: target, scope, release, status, executor, who shipped it, where it can be seen and its error when it failed. Without `deployment`, the app's latest."""
        project, app = app_in_project(remote, id)

        return lookup.find(remote, project.id, app.id, deployment)

    @tool(mcp, operation("deployments", "status"), annotations=READ_ONLY)
    def deployments_status(
        id: AppId, deployment: Deployment = None
    ) -> schemas.DeploymentStatus:
        """Where a deployment stands: queued, running, succeeded, failed or canceled, and `finished` once it is over. Without `deployment`, the app's latest."""
        project, app = app_in_project(remote, id)

        return lookup.summary(lookup.find(remote, project.id, app.id, deployment))

    @tool(mcp, operation("deployments", "logs"), annotations=READ_ONLY)
    def deployments_logs(
        id: AppId,
        deployment: Deployment = None,
        after: Annotated[
            int,
            Field(
                ge=0,
                description="Lines already read: pass the `next` of the previous answer to get only new ones",
            ),
        ] = 0,
    ) -> schemas.JobLogs:
        """What the platform wrote while it ran a deployment, from line `after` on. `finished` false means more may come: call again with after=next until it is true. A deployment made outside the platform has no log here. Without `deployment`, the app's latest."""
        project, app = app_in_project(remote, id)
        page = lookup.logs(
            remote, lookup.find(remote, project.id, app.id, deployment), after
        )

        return page.model_copy(update={"status": shown(page.status)})

    @tool(mcp, operation("deployments", "wait"), annotations=READ_ONLY)
    def deployments_wait(
        id: AppId,
        deployment: Deployment = None,
        timeout: Annotated[
            float,
            Field(
                ge=0,
                le=WAIT_SECONDS,
                description="Seconds to wait for it to finish before answering as it stands",
            ),
        ] = 300,
    ) -> schemas.DeploymentStatus:
        """Wait until a deployment finishes, for at most `timeout` seconds, and answer where it stands: `finished` false means it still runs, so call again. Without `deployment`, the app's latest."""
        project, app = app_in_project(remote, id)

        return lookup.summary(
            lookup.wait(remote, project.id, app.id, deployment, timeout)
        )

    @tool(
        mcp,
        operation("deployments", "prompt"),
        aliases=("deploy_fix_prompt", "deployments_fix"),
        annotations=READ_ONLY,
    )
    def deploy_fix_prompt(
        id: AppId,
        deployment: Annotated[
            str, Field(description="A deployment id from deployments_list")
        ],
    ) -> str:
        """The Markdown brief that makes any coding agent fix one failed deployment: the error, the tail of the platform job's log, target, kind, stage, version and tag, the release's readiness for the stage, the CI run and the tail of its failed stage's log when a CI runs the target, the last successful deploy of the target, and the next steps (apps_diagnose, fix on a branch, releases_create, redeploy) with the platform's git-flow rules. Secrets are masked. A deployment that did not fail is described as it is. Same brief as the Deployments screen's Copy prompt."""
        project, app = app_in_project(remote, id)

        return remote.deploy_fix_prompt(project.id, app.id, deployment, org_of(project))

    @tool(
        mcp,
        operation("deployments", "brief"),
        aliases=("rollback_prompt",),
        annotations=READ_ONLY,
    )
    def rollback_prompt(
        id: AppId,
        target: Annotated[
            str, Field(description="A target name from deployments_list")
        ],
        stage: Annotated[
            str | None,
            Field(
                description="The scope to roll back, as the target's deployments name it; none for deployments recorded without one"
            ),
        ] = None,
    ) -> str:
        """The Markdown brief that makes any coding agent roll one deploy target back in one scope: the release it runs, the earlier successful ones, the releases going back undoes, the migrations between them where the platform can see them, the risks, and the steps with the platform's tools (releases_readiness, a deploy dry run of the earlier tag, then the deploy). Same data as the Deployments screen; paste it into any agent terminal or follow it yourself."""
        project, app = app_in_project(remote, id)

        return remote.rollback_prompt(
            project.id, app.id, target, stage, org_of(project)
        )

    @tool(mcp, operation("deployments", "record"), annotations=REACHES_OUT)
    def deployments_record(
        id: AppId,
        target: Annotated[
            str, Field(description="A target name from deployments_list")
        ],
        version: Annotated[
            str, Field(description="The release that was shipped: 1.4.0 or v1.4.0")
        ],
        stage: Annotated[
            str | None, Field(description="The deploy scope the release reached")
        ] = None,
        url: Annotated[
            str | None, Field(description="Where it can be seen, if anywhere")
        ] = None,
        ok: Annotated[
            bool, Field(description="false records a failed delivery")
        ] = True,
    ) -> schemas.DeploymentRow:
        """Record a deployment someone made outside the platform — a release that reached a target by hand or by a pipeline the platform does not observe. A deployment always references a release: `version` must be a tag."""
        project, app = app_in_project(remote, id)

        return remote.record_deployment(
            project.id, app.id, target, version, stage, url, None, ok
        )
