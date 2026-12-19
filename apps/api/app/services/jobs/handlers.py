"""One callable per job kind, built on the same services the API uses; the worker only claims jobs and dispatches here."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from action_platform.abc.ci_runner import CIRunner
from action_platform.core import rest
from action_platform.core.context import DeployResult
from action_platform.core.exception import ActionPlatformError, DeployError, NotRunHere
from action_platform.core.flow.gitflow import STABLE as STABLE_BRANCHES
from action_platform.core.release.tags import join_tag
from action_platform.core.rollout import strategy as strategy_of, validate_safety
from action_platform.core.scopes import shape_of
from action_platform.core.security.redact import redact
from action_platform.runtime import dispatch
from action_platform.runtime.settings import settings
from app.core.auth.crypto import Sealer
from app.core.db.database import Database
from app.core.db.models import App, Organization, Project, Release
from app.core.shared.clock import now
from app.core.shared.credentials import Credentials
from app.core.shared.urls import GitUrl
from app.modules.agents.jobs import register_jobs as register_agents_jobs
from app.modules.governance import (
    ApprovalRequests,
    FreezesService,
    Held,
    Requester,
    RequestStore,
    approved_run,
    loads,
)
from app.modules.governance.jobs import register_jobs as register_governance_jobs
from app.modules.live.jobs import register_jobs as register_live_jobs
from app.modules.services import AppServicesService, DeployGrant
from app.repositories.base import row_of
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.integrations.host_budget import (
    QuotaMeter,
    ResponseStore,
    host_key_of,
)
from app.repositories.projects import ProjectsRepository
from app.repositories.releases import ReadinessStore
from app.repositories.scopes import ScopeStore
from app.repositories.workspace.registry import Registry
from app.repositories.workspace.snapshots import SnapshotStore
from app.schemas import (
    DeployRequest,
    MergeRequest,
    PushBranchRequest,
    ReleaseRequest,
    SourceCredentials,
    SyncRequest,
)
from app.services.activity import (
    ActivityService,
    MergeService,
    PullRequestMoved,
    PushService,
)
from app.services.activity.back_merge import BackMergeService, BackMergeWatch
from app.services.ai import AiTasks
from app.services.ai_fix import AiFix
from app.services.ai_fix.watch import AiFixWatch
from app.services.ci import sync_runs
from app.services.configuration.change_flow import ChangeFlow
from app.services.configuration.change_runs import ChangeRunWatch
from app.services.deployments import (
    AppCiRunners,
    DeployEnv,
    DeploymentRecords,
    DeploymentsService,
    MigrationRun,
    NameMigration,
    Rollout,
    stepped,
    sync_observed,
)
from app.services.deployments.identity import AppIdentity
from app.services.deployments.watch import DeploymentWatch
from app.services.integrations.hosts import AppHostCredentials
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.integrations.plugins import (
    ConnectionChecks,
    ConnectionSweep,
)
from app.services.jobs.context import JobContext
from app.services.jobs.kinds import Kind
from app.services.jobs.locks import (
    DEPLOY,
    PROTECTION,
    SECURITY,
    WORKSPACE,
    JobLocks,
    keys_of,
    stack_keys,
)
from app.services.jobs.queue import LOWEST, JobQueue, retried
from app.services.jobs.registry import JobServices, register
from app.services.jobs.retention import RetentionSweep
from app.services.organization import AuditKind, AuditTrail
from app.services.organization.removal import OrganizationRemoval
from app.services.projects.adoption import BulkInstall, InstallOptions
from app.services.projects.apps import AppService
from app.services.projects.organization_import import OrganizationImport
from app.services.projects.organization_import.directory import ImportDirectory
from app.services.projects.removal import ProjectRemoval
from app.services.projects.sync_sweep import RATE_LIMIT_PAUSE, SyncSweep
from app.services.protection import ProtectionService, ProtectionSweep
from app.services.releases import (
    ReadinessRequests,
    ReadinessService,
    ReleaseNotesService,
    ReleasesService,
    ReleaseStore,
)
from app.services.scopes import HealthSweep, ScopesService
from app.services.security import PushScan, SecurityFix, SecurityScan, SecuritySweep
from app.services.security.sweep import scan_payload
from app.services.service_access.defaults import RepoDefaults
from app.services.workspace import git_auth as auth
from app.services.workspace.app_context import AppContext
from app.services.workspace.host import host_refs
from app.services.workspace.remote_snapshot import from_host
from app.services.workspace.snapshot import SnapshotService

HELD_RUN_KEYS = (
    "path",
    "method",
    "registry_id",
    "organization_id",
    "app_id",
    "user_id",
    "via",
    "agent",
)
log = logging.getLogger(__name__)


class JobHandlers:
    def __init__(
        self,
        database: Database,
        sealer: Sealer | None,
        registry: Registry,
        invites: Any = None,
    ) -> None:
        self.database = database
        self.sealer = sealer
        self.registry = registry
        self.invites = invites
        self.configs = ConfigStore(database)

    @classmethod
    def of(cls, services: JobServices) -> JobHandlers:
        return cls(
            services.database, services.sealer, services.registry, services.invites
        )

    def context(self, payload: dict[str, Any]) -> JobContext:
        return JobContext.of(payload, self.database, self.sealer)

    def sync(self, payload: dict[str, Any]) -> Any:
        ctx = self.context(payload)
        request = SyncRequest(**ctx.body)
        credentials = request.credentials or self._host_credentials(ctx)
        before = self._digest(ctx.registry_id)
        pushes = PushScan(self.registry, JobQueue(self.database))
        head = pushes.head(ctx.registry_id)
        key = host_key_of(
            ctx.organization.id if ctx.organization else None,
            ctx.app.source_host_id if ctx.app else None,
        )
        meter = QuotaMeter(self.database, key)
        cache = ResponseStore(self.database, ctx.app.id) if ctx.app else None
        clone = JobLocks(self.database).require(
            keys_of((WORKSPACE,), ctx.app.id if ctx.app else None, payload)
        )

        try:
            with rest.transport(cache=cache, meter=meter):
                result = AppService(self.registry).sync(
                    ctx.registry_id, credentials, reset=request.reset, clone=clone
                )

                if payload.get("scheduled") and self._digest(ctx.registry_id) == before:
                    return result

                if ctx.app is not None:
                    SyncSweep(self.database, JobQueue(self.database)).changed(
                        ctx.app.id
                    )
                    self._scan_after_push(pushes, ctx, head, credentials)

                self.import_activity(payload)
        except rest.RateLimited as e:
            return self._backed_off(ctx, key, e)
        finally:
            meter.flush()

            if cache is not None:
                cache.flush()

        return result

    def _scan_after_push(
        self,
        pushes: PushScan,
        ctx: JobContext,
        head: Any,
        credentials: SourceCredentials | None,
    ) -> None:
        if ctx.app is None or ctx.organization is None:
            return

        try:
            pushes.after_sync(ctx.organization.id, ctx.app, head, credentials)
        except Exception:
            log.warning("scan after push of %s failed", ctx.app.id, exc_info=True)

    def _backed_off(
        self, ctx: JobContext, host_key: str, error: rest.RateLimited
    ) -> dict[str, Any]:
        until = error.reset_at or now() + RATE_LIMIT_PAUSE

        if ctx.app is not None:
            SyncSweep(self.database, JobQueue(self.database)).defer(ctx.app.id, until)

        log.warning("code host quota spent for %s until %s: %s", host_key, until, error)

        return {"rate_limited_until": until.isoformat(), "reason": str(error)}

    def _digest(self, registry_id: str) -> str | None:
        found = SnapshotStore(self.database).get(registry_id)

        return found[0].get("refs_digest") if found else None

    def connection_check(self, payload: dict[str, Any]) -> Any:
        with self.database.session() as db:
            organization = db.get(Organization, payload["organization_id"])

        if organization is None:
            return {"skipped": "organization is gone"}

        found = ConnectionChecks(
            self.database, self.sealer, settings.api.public_url
        ).run(organization, payload["plugin"])

        return {"plugin": found["plugin"], "status": found["status"]}

    def connection_sweep(self, payload: dict[str, Any]) -> Any:
        return ConnectionSweep(self.database, JobQueue(self.database)).run()

    def health_sweep(self, payload: dict[str, Any]) -> Any:
        return HealthSweep(self.database, JobQueue(self.database)).run()

    def retention_sweep(self, payload: dict[str, Any]) -> Any:
        return RetentionSweep(
            self.database,
            JobQueue(self.database),
            settings.database.job_retention_days,
            settings.database.event_retention_days,
        ).run()

    def sync_sweep(self, payload: dict[str, Any]) -> Any:
        queue = JobQueue(self.database)
        done = SyncSweep(self.database, queue).run()

        return {
            **done,
            "ai_fix_checks": AiFixWatch(self.database, queue).sweep(),
            "change_run_checks": ChangeRunWatch(self.database, queue).sweep(),
            "back_merge_checks": BackMergeWatch(self.database, queue).sweep(),
            "deployment_checks": DeploymentWatch(self.database, queue).sweep(),
        }

    def deployments_sync(self, payload: dict[str, Any]) -> Any:
        """The app's observed pipelines read again, so a deployment recorded while its run went on gets the run's end."""
        registry_id = payload["registry_id"]
        repo = GitUrl(self._url_of(registry_id)).repo

        with self.database.session() as db:
            app = row_of(db, App, payload["app_id"])

        if not repo:
            return {"deployments": None}

        return {
            "deployments": self._import_deployments(
                payload["organization_id"], app, registry_id, repo
            )
        }

    def _back_merges(self, queue: Any = None) -> BackMergeService:
        return BackMergeService(
            self.database,
            self.sealer,
            self.registry,
            queue or JobQueue(self.database),
            self.configs,
        )

    def back_merge(self, payload: dict[str, Any]) -> Any:
        return self._back_merges().run(payload)

    def _after_stable(
        self, ctx: JobContext, base: str, ref: str, trigger: str, user_id: Any
    ) -> None:
        try:
            self._back_merges().after_stable(
                ctx.organization.id if ctx.organization else None,
                ctx.app.id if ctx.app else None,
                base,
                ref,
                trigger,
                user_id,
            )
        except Exception:
            log.warning("back-merge after %s not queued", trigger, exc_info=True)

    def _host_credentials(self, ctx: JobContext) -> SourceCredentials | None:
        """The app's source host token, for jobs nobody signed — a webhook's sync, a deploy or a tear-down whose clone is gone."""
        return self._app_credentials(ctx.organization, ctx.app)

    def _app_credentials(
        self, organization: Organization | None, app: App | None
    ) -> SourceCredentials | None:
        return AppHostCredentials(self.database, self.sealer).of(
            organization.id if organization else None, app
        )

    def _deploy_env(
        self, organization: Organization | None, app: App | None
    ) -> dict[str, Any]:
        guard = DeployEnv(self.database, self.sealer).connections(organization, app)

        return {"env": dict(guard.env), "guard": guard}

    def _ci_runners(self, ctx: JobContext) -> list[CIRunner]:
        with self.database.session() as db:
            return AppCiRunners(db, self.sealer).of(ctx.app)

    def release(self, payload: dict[str, Any]) -> Any:
        ctx = self.context(payload)
        request = ReleaseRequest(**ctx.body)
        approval = payload.get("approval")

        if approval and not payload.get("approved"):
            return self._release_shown(ctx, payload, request, approval)

        if approval:
            stale = self._release_moved(ctx, request, approval)

            if stale is not None:
                return stale

        if not approval and not request.dry_run:
            held = self._release_held(ctx, payload, request)

            if held is not None:
                return held

        if not approval:
            return self._release(ctx, payload, request)

        def run(done: Callable[[dict[str, Any]], None]) -> Any:
            result = self._release(ctx, payload, request)
            done({"next": result.get("next")})

            return result

        return approved_run(self.database, approval, payload, run)

    def _release_held(
        self, ctx: JobContext, payload: dict[str, Any], request: ReleaseRequest
    ) -> dict | None:
        """A release queued without the gate (a change run, say) that the policy holds: the job opens its request with the dry run shown and releases nothing."""
        app, organization = ctx.app, ctx.organization
        approvals = ApprovalRequests(self.database, JobQueue(self.database))

        if (
            app is None
            or organization is None
            or not approvals.holds(organization.id, app.project_id, "release")
        ):
            return None

        shown = self._release_plan(ctx, request)
        user = payload.get("user_id")

        with self.database.session() as db:
            name = DeploymentRecords(db, self.sealer).actor_name(user)

        row = approvals.hold(
            Held(
                "release",
                organization.id,
                f"{app.name} {shown['next']} from {shown['branch']}",
                {
                    "kind": Kind.RELEASE,
                    "payload": {
                        **{k: payload.get(k) for k in HELD_RUN_KEYS},
                        "body": {**(payload.get("body") or {}), "dry_run": False},
                    },
                },
                shown,
                app.project_id,
                app.id,
            ),
            Requester(
                user or None,
                name,
                payload.get("via"),
                bool(payload.get("agent")),
            ),
        )

        return {
            **shown["dry_run"],
            "approval": row.id,
            "message": f"waiting for approval: {row.id}",
        }

    def _release_plan(self, ctx: JobContext, request: ReleaseRequest) -> dict:
        """The release's dry run and the commit its branch is at, which an approval holds on to."""
        plan = ReleasesService(self.registry).release(
            ctx.registry_id, request.model_copy(update={"dry_run": True})
        )
        refs = host_refs(self.registry.get(ctx.registry_id).url, request.credentials)

        return {
            "branch": plan.get("branch"),
            "sha": refs.branches.get(plan.get("branch") or ""),
            "next": plan.get("next"),
            "current": plan.get("current"),
            "prerelease": plan.get("prerelease"),
            "dry_run": plan,
        }

    def _release_shown(
        self,
        ctx: JobContext,
        payload: dict[str, Any],
        request: ReleaseRequest,
        approval: str,
    ) -> dict:
        """A release the policy holds: its dry run shown on the request, nothing released."""
        approvals = ApprovalRequests(self.database, JobQueue(self.database))

        try:
            shown = self._release_plan(ctx, request)
        except Exception as e:
            if not retried(e, payload):
                approvals.void(approval, f"the release could not be planned: {e}")

            raise

        name = ctx.app.name if ctx.app is not None else ctx.registry_id
        approvals.show(
            approval, shown, f"{name} {shown['next']} from {shown['branch']}"
        )

        return {
            **shown["dry_run"],
            "approval": approval,
            "message": f"waiting for approval: {approval}",
        }

    def _release_moved(
        self, ctx: JobContext, request: ReleaseRequest, approval: str
    ) -> dict | None:
        """An approved release runs only while its branch and next version are the ones shown; otherwise its request is cancelled."""
        approvals = ApprovalRequests(self.database, JobQueue(self.database))
        row = approvals.approved(approval)

        if row is None:
            return {"approval": approval, "skipped": "the request is not approved"}

        shown = loads(row.snapshot, {})
        now = self._release_plan(ctx, request)
        reason = None

        if not (shown.get("sha") and shown.get("next")):
            reason = "it was approved before its dry run was shown; ask again"
        elif now["sha"] != shown["sha"]:
            reason = f"a new commit landed on {now['branch']} after it was approved; ask again"
        elif now["next"] != shown["next"]:
            reason = (
                f"the next version is {now['next']} now, not {shown['next']}; ask again"
            )

        if reason is None:
            return None

        approvals.void(approval, reason)

        return {"approval": approval, "cancelled": reason}

    def _release(
        self, ctx: JobContext, payload: dict[str, Any], request: ReleaseRequest
    ) -> Any:
        identity = AppIdentity(self.database, self.sealer, settings.api.public_url)
        describe = (
            None
            if request.dry_run
            else ReleaseNotesService(
                self.database, self.sealer, self.registry
            ).describer(
                ctx.organization,
                ctx.app,
                request.credentials,
                self.registry.get(ctx.registry_id).url,
            )
        )
        result = ReleasesService(
            self.registry, identity=identity.minter(ctx.organization, ctx.app)
        ).release(ctx.registry_id, request, describe)

        if not request.dry_run and ctx.app is not None:
            self._record_release(ctx, request, result, payload.get("user_id"))

        if not request.dry_run:
            self._snapshot(ctx.registry_id, request.credentials)

            if not result.get("prerelease"):
                self._after_stable(
                    ctx,
                    result.get("branch") or "",
                    result.get("next") or "",
                    f"release {result.get('next')}",
                    payload.get("user_id"),
                )

            if ctx.app is not None:
                SyncSweep(self.database, JobQueue(self.database)).changed(ctx.app.id)

        self._import_after(payload)

        return result

    def push(self, payload: dict[str, Any]) -> Any:
        ctx = self.context(payload)
        result = PushService(self.registry, self.configs).push(
            ctx.registry_id, PushBranchRequest(**ctx.body)
        )
        warning = self._import_after(payload)

        if warning:
            result = {**result, "warnings": [warning]}

        return result

    def merge(self, payload: dict[str, Any]) -> Any:
        ctx = self.context(payload)
        request = MergeRequest(**ctx.body)
        approval = payload.get("approval")

        if approval and not payload.get("approved"):
            return self._merge_shown(ctx, payload, request, approval)

        if approval:
            shown, stale = self._merge_moved(ctx, request, approval)

            if stale is not None:
                return stale

            return self._approved_merge(ctx, payload, request, approval, shown)

        if not request.dry_run:
            held = self._merge_held(ctx, payload, request)

            if held is not None:
                return held

        return self._merge(ctx, payload, request)

    def _approved_merge(
        self,
        ctx: JobContext,
        payload: dict[str, Any],
        request: MergeRequest,
        approval: str,
        shown: dict[str, Any],
    ) -> Any:
        """The merge an approval allows: only the head commit and base it showed; a pull request that moved since is cancelled, not merged."""
        try:
            return approved_run(
                self.database,
                approval,
                payload,
                lambda done: self._merge(
                    ctx,
                    payload,
                    request,
                    shown,
                    lambda result: done(
                        {
                            "merged": bool(result.get("merged")),
                            "merge_sha": result.get("merge_sha"),
                        }
                    ),
                ),
                (PullRequestMoved,),
            )
        except PullRequestMoved as e:
            reason = f"{e}; ask again"
            ApprovalRequests(self.database, JobQueue(self.database)).void(
                approval, reason
            )

            return {"approval": approval, "cancelled": reason}

    def _merge_plan(self, ctx: JobContext, request: MergeRequest) -> dict:
        """The merge's dry run: the pull request, the head commit an approval holds on to, and what would stop it."""
        plan = MergeService(self.registry, self.configs).merge(
            ctx.registry_id, request.model_copy(update={"dry_run": True})
        )

        return {
            "number": plan.get("number"),
            "url": plan.get("url"),
            "head": plan.get("head"),
            "base": plan.get("base"),
            "sha": plan.get("sha"),
            "method": plan.get("method"),
            "ok": plan.get("ok"),
            "problems": plan.get("problems") or [],
            "dry_run": plan,
        }

    def _merge_title(self, ctx: JobContext, shown: dict) -> str:
        name = ctx.app.name if ctx.app is not None else ctx.registry_id

        return f"{name} #{shown['number']} → {shown['base']}"

    def _merge_shown(
        self,
        ctx: JobContext,
        payload: dict[str, Any],
        request: MergeRequest,
        approval: str,
    ) -> Any:
        """A merge the policy holds: its dry run shown on the request, nothing merged; a pull request that turns out not to target the stable branch merges without one."""
        approvals = ApprovalRequests(self.database, JobQueue(self.database))

        try:
            shown = self._merge_plan(ctx, request)
        except Exception as e:
            if not retried(e, payload):
                approvals.void(approval, f"the merge could not be planned: {e}")

            raise

        if shown["base"] not in STABLE_BRANCHES:
            approvals.void(
                approval,
                f"#{shown['number']} targets {shown['base']}, which needs no approval",
            )

            return self._merge(
                ctx,
                payload,
                request.model_copy(update={"dry_run": False}),
                {"base": shown["base"]},
            )

        approvals.show(approval, shown, self._merge_title(ctx, shown))

        return {
            **shown["dry_run"],
            "approval": approval,
            "message": f"waiting for approval: {approval}",
        }

    def _merge_held(
        self, ctx: JobContext, payload: dict[str, Any], request: MergeRequest
    ) -> dict | None:
        """A merge into the stable branch of a pull request the gate could not place: the job opens its request and merges nothing."""
        app, organization = ctx.app, ctx.organization
        approvals = ApprovalRequests(self.database, JobQueue(self.database))

        if (
            app is None
            or organization is None
            or not approvals.holds(organization.id, app.project_id, "merge")
        ):
            return None

        shown = self._merge_plan(ctx, request)

        if shown["base"] not in STABLE_BRANCHES:
            return None

        user = payload.get("user_id")

        with self.database.session() as db:
            name = DeploymentRecords(db, self.sealer).actor_name(user)

        row = approvals.hold(
            Held(
                "merge",
                organization.id,
                self._merge_title(ctx, shown),
                {
                    "kind": Kind.MERGE,
                    "payload": {
                        **{k: payload.get(k) for k in HELD_RUN_KEYS},
                        "body": {**(payload.get("body") or {}), "dry_run": False},
                    },
                },
                shown,
                app.project_id,
                app.id,
            ),
            Requester(
                user or None,
                name,
                payload.get("via"),
                bool(payload.get("agent")),
            ),
        )

        return {
            **shown["dry_run"],
            "approval": row.id,
            "message": f"waiting for approval: {row.id}",
        }

    def _merge_moved(
        self, ctx: JobContext, request: MergeRequest, approval: str
    ) -> tuple[dict[str, Any], dict | None]:
        """An approved merge runs only while the pull request's head is the commit shown; otherwise its request is cancelled."""
        approvals = ApprovalRequests(self.database, JobQueue(self.database))
        row = approvals.approved(approval)

        if row is None:
            return {}, {"approval": approval, "skipped": "the request is not approved"}

        shown = loads(row.snapshot, {})
        reason: str | None

        if not shown.get("sha"):
            reason = "it was approved before its dry run was shown; ask again"
        else:
            now = self._merge_plan(ctx, request)
            reason = (
                f"the head of #{now['number']} moved after it was approved; ask again"
                if now["sha"] != shown["sha"]
                else None
            )

        if reason is None:
            return shown, None

        approvals.void(approval, reason)

        return shown, {"approval": approval, "cancelled": reason}

    def _merge(
        self,
        ctx: JobContext,
        payload: dict[str, Any],
        request: MergeRequest,
        expected: dict[str, Any] | None = None,
        merged: Callable[[dict], None] | None = None,
    ) -> Any:
        """`expected` pins the head commit (`sha`) and the `base` the merge may land; `merged` hears of it as soon as the code host merged."""
        pinned = expected or {}
        result = MergeService(self.registry, self.configs).merge(
            ctx.registry_id, request, pinned.get("sha"), pinned.get("base")
        )

        if merged is not None and result.get("merged"):
            merged(result)

        if result.get("merged"):
            self._after_stable(
                ctx,
                result.get("base") or "",
                (result.get("merge_sha") or result.get("sha") or "")[:7],
                f"merge #{result.get('number')}",
                payload.get("user_id"),
            )

        self._import_after(payload)

        return result

    def protection(self, payload: dict[str, Any]) -> Any:
        ctx = self.context(payload)

        if ctx.app is None or ctx.organization is None:
            return {"skipped": "no app"}

        service = ProtectionService(
            self.database.session, self.sealer, AppContext(self.registry, self.configs)
        )

        if ctx.body.get("action") == "apply":
            state = service.apply(
                ctx.organization.id, ctx.app, payload.get("actor") or "platform"
            )
        else:
            state = service.reconcile(ctx.organization.id, ctx.app)

        return state.as_dict() if state is not None else {"skipped": "not enforced"}

    def security_scan(self, payload: dict[str, Any]) -> Any:
        outcome = SecurityScan(
            self.database, self.sealer, self.registry, self.configs
        ).run(payload["app_id"])

        if outcome.rate_limited_until is not None:
            with self.database.session() as db:
                app = db.get(App, payload["app_id"])

            if app is not None:
                JobQueue(self.database).enqueue(
                    Kind.SECURITY_SCAN,
                    scan_payload(payload["organization_id"], app),
                    organization_id=payload["organization_id"],
                    app_id=app.id,
                    run_after=outcome.rate_limited_until,
                    priority=LOWEST,
                )

        return outcome.as_dict()

    def security_fix(self, payload: dict[str, Any]) -> Any:
        return SecurityFix(self.database, self.sealer, self.registry, self.configs).run(
            payload["app_id"]
        )

    def ai_fix(self, payload: dict[str, Any]) -> Any:
        return AiFix(
            self.database,
            self.sealer,
            self.registry,
            self.configs,
            public_url=settings.api.public_url,
        ).run(payload["job_id"], payload)

    def security_sweep(self, payload: dict[str, Any]) -> Any:
        return SecuritySweep(self.database, JobQueue(self.database)).run()

    def protection_sweep(self, payload: dict[str, Any]) -> Any:
        return ProtectionSweep(self.database, JobQueue(self.database)).run()

    def _snapshot(
        self, registry_id: str, credentials: SourceCredentials | None
    ) -> None:
        """What the app pages show after a release, read from the host; from the clone only when the host cannot answer."""
        try:
            if from_host(self.registry, self.configs, registry_id, credentials) is None:
                SnapshotService(self.registry, self.configs).take(registry_id)
        except Exception:
            log.warning("snapshot of %s failed", registry_id, exc_info=True)

    def _record_release(
        self, ctx: JobContext, request: ReleaseRequest, result: dict, user_id: Any
    ) -> None:
        app, organization = ctx.require_app(), ctx.require_organization()

        with self.database.session() as db:
            store = ReleaseStore(db)
            release = store.ensure(
                app.id,
                join_tag(request.component or "", result["next"]),
                "platform",
                shape=shape_of(result["next"], request.branch),
                name=request.name or None,
                body=result.get("changelog") or None,
                author=DeploymentRecords(db, self.sealer).actor_name(user_id),
                prerelease=bool(result.get("prerelease")),
                published_at=now(),
            )
            db.flush()
            release_id, tag = release.id, release.tag

        with self.database.session() as db:
            stages = tuple(
                ScopesService(db, self.configs).names(row_of(db, App, app.id))
            )

        if not stages:
            return

        ReadinessRequests(self.database, JobQueue(self.database)).request(
            organization.id,
            app,
            release_id,
            tag,
            stages=stages,
            user_id=user_id,
        )

    def readiness(self, payload: dict[str, Any]) -> Any:
        ctx = self.context(payload)
        tag = str(ctx.body.get("tag") or "")
        stage = str(ctx.body.get("stage") or "")

        if not stage:
            raise ActionPlatformError("readiness needs a scope")

        app = ctx.require_app()

        with self.database.session() as db:
            release = ReleaseStore(db).get(app.id, tag)

            if release is None:
                raise ActionPlatformError(f"no release {tag} for this app")

            ReadinessStore(db).running(release.id, stage)
            release_id, shape = release.id, release.shape

        meter = QuotaMeter(
            self.database,
            host_key_of(
                ctx.organization.id if ctx.organization else None,
                app.source_host_id,
            ),
        )
        cache = ResponseStore(self.database, app.id)

        try:
            scopes = self._scopes(app)
            identity = AppIdentity(self.database, self.sealer, settings.api.public_url)
            credentials = self._host_credentials(ctx)
            service = ReadinessService(
                self.registry,
                identity=identity.minter(ctx.organization, app, stage),
                **self._deploy_env(ctx.organization, app),
                credentials=credentials,
                ci=self._ci_runners(ctx),
            )

            with (
                auth.git_auth(credentials),
                rest.transport(cache=cache, meter=meter),
            ):
                checks = service.check(
                    ctx.registry_id,
                    tag,
                    stage,
                    shape=shape,
                    scopes=scopes,
                    strategy=ctx.body.get("strategy") or None,
                )
        except Exception as e:
            with self.database.session() as db:
                store, release = ReadinessStore(db), row_of(db, Release, release_id)

                if retried(e, payload):
                    store.queued(release, stage, payload.get("job_id"))
                else:
                    store.failed(release, stage, str(e), payload.get("job_id"))

            raise
        finally:
            meter.flush()
            cache.flush()

        with self.database.session() as db:
            row = ReadinessStore(db).done(
                row_of(db, Release, release_id), stage, checks, payload.get("job_id")
            )

            return {
                "tag": tag,
                "stage": stage,
                "ok": row.ok,
                "checks": ReadinessStore.checks_of(row),
            }

    def _deploy_service(
        self,
        ctx: JobContext,
        stage: str | None,
        credentials: Any,
        prefix: str | None = None,
    ) -> DeploymentsService:
        identity = AppIdentity(self.database, self.sealer, settings.api.public_url)

        return DeploymentsService(
            self.registry,
            identity=identity.minter(ctx.organization, ctx.app, stage, prefix),
            **self._deploy_env(ctx.organization, ctx.app),
            credentials=credentials,
            ci=self._ci_runners(ctx),
        )

    def deploy(self, payload: dict[str, Any]) -> Any:
        ctx = self.context(payload)
        request = DeployRequest(**ctx.body)
        credentials = self._host_credentials(ctx)
        service = self._deploy_service(ctx, request.stage, credentials)

        keys: list[str] = []

        if not request.dry_run:
            self._frozen(ctx, payload, request.stage, request.version)
            request = self._held(ctx, payload, request)

            with auth.git_auth(credentials):
                keys = stack_keys(service.lock_keys(ctx.registry_id, request))

        with JobLocks(self.database).require(keys):
            return self._deploy(ctx, payload, request, service, credentials)

    def _deploy(
        self,
        ctx: JobContext,
        payload: dict[str, Any],
        request: DeployRequest,
        service: DeploymentsService,
        credentials: Any,
    ) -> Any:
        if not request.dry_run and stepped(request.strategy, request.safety):
            return self._rollout(ctx, payload, request, service, credentials)

        started = now()
        recorded = request

        if not request.dry_run:
            with auth.git_auth(credentials):
                recorded = request.model_copy(
                    update={
                        "version": service.release_of(ctx.registry_id, request.version)
                    }
                )

            self._record_deploy_start(ctx, payload, recorded, started)

        grants = [] if request.dry_run else self._deploy_grants(ctx, request)
        workload_env = {k: v for g in grants for k, v in g.environment.items()}

        try:
            with auth.git_auth(credentials):
                results = service.deploy(ctx.registry_id, request, workload_env)
        except Exception as e:
            self._close_grants(grants, False)
            leaked = any(v and v in str(e) for v in workload_env.values())
            reason = redact(str(e), workload_env.values()) if leaked else str(e)

            if isinstance(e, NotRunHere):
                self._discard_deploy_start(ctx, payload)
            elif not request.dry_run and not isinstance(e, dispatch.Suspended):
                self._record_deploy_failure(ctx, payload, recorded, started, reason)

            if leaked:
                raise DeployError(reason) from None

            raise

        self._close_grants(grants, all(r["ok"] for r in results))

        if not request.dry_run:
            self._record_deploy(ctx, payload, request, started, results)

        return results

    def _deploy_grants(
        self, ctx: JobContext, request: DeployRequest
    ) -> list[DeployGrant]:
        """What the services the app enabled hand this deploy's workload, committed before it ships so the target never runs with something the platform does not know."""
        scope = request.scope or request.stage

        if ctx.app is None or ctx.organization is None or not scope:
            return []

        with self.database.session() as db:
            return AppServicesService(db).deploy_grants(
                ctx.organization.id, ctx.app.id, scope
            )

    def _close_grants(self, grants: list[DeployGrant], succeeded: bool) -> None:
        """A deploy that succeeded retires what earlier deploys were granted; one that failed withdraws its own grants and leaves the earlier ones."""
        if not grants:
            return

        with self.database.session() as db:
            services = AppServicesService(db)

            if succeeded:
                services.settle(grants)
            else:
                services.discard(grants)

    def _frozen(
        self,
        ctx: JobContext,
        payload: dict[str, Any],
        stage: str | None,
        version: str | None,
    ) -> None:
        """A deploy job that reaches a scope a freeze holds now ships nothing, whatever queued it and whenever; a hotfix release passes and waits for an approval, and a job resumed after it began deploying finishes what it started."""
        if ctx.app is None or ctx.organization is None or not stage:
            return

        with self.database.session() as db:
            app = row_of(db, App, ctx.app.id)
            criticality = ScopesService(db, self.configs).get(app, stage).criticality
            freezes = FreezesService(db)
            hold = freezes.hold(app, ctx.organization.id, criticality)

            if (
                hold is None
                or freezes.is_hotfix(app, version)
                or RequestStore(db).deployments_of_job(payload.get("job_id"))
            ):
                return

            check = hold.check(stage)

        reason = (
            f"{check.id}: {check.detail}; only a hotfix release ships during a freeze"
        )
        ApprovalRequests(self.database, JobQueue(self.database)).fail(
            payload.get("job_id"), reason
        )

        raise ActionPlatformError(
            f"{version or 'this release'} is not deployable to {stage} — {reason}"
        )

    def _held(
        self, ctx: JobContext, payload: dict[str, Any], request: DeployRequest
    ) -> DeployRequest:
        """The deploy with the approval step its scope's policy asks for, whatever path queued it; a deploy that waits without a request (queued by a change run, say) gets one, made by whoever queued it."""
        if ctx.app is None or ctx.organization is None or not request.stage:
            return request

        approvals = ApprovalRequests(self.database, JobQueue(self.database))

        with self.database.session() as db:
            app = row_of(db, App, ctx.app.id)
            criticality = (
                ScopesService(db, self.configs).get(app, request.stage).criticality
            )
            need = approvals.requirement(
                db,
                app,
                ctx.organization.id,
                request.stage,
                criticality,
                request.version,
                request.safety,
            )

            if need is None:
                return request

            if (
                payload.get("job_id")
                and approvals.for_deployment(payload["job_id"]) is None
            ):
                user = payload.get("user_id")
                approvals.open(
                    db,
                    need,
                    app,
                    ctx.organization.id,
                    request.stage,
                    request.version,
                    payload["job_id"],
                    Requester(
                        user or None,
                        DeploymentRecords(db, self.sealer).actor_name(user),
                        "platform",
                        False,
                    ),
                    dict(ctx.body),
                )

        return request.model_copy(update={"safety": need.safety})

    def _opened(
        self,
        ctx: JobContext,
        payload: dict[str, Any],
        request: DeployRequest,
        service: DeploymentsService,
        version: str,
    ) -> None:
        """The dry run an approver is shown, kept on the deploy's approval request, which opens with it."""
        approvals = ApprovalRequests(self.database, JobQueue(self.database))

        if approvals.for_deployment(payload.get("job_id")) is None:
            return

        try:
            shown: Any = service.deploy(
                ctx.registry_id,
                request.model_copy(update={"dry_run": True, "version": version}),
            )
        except ActionPlatformError as e:
            shown = {"ok": False, "error": str(e)}

        approvals.attach(payload.get("job_id"), version, shown)

    def _rollout(
        self,
        ctx: JobContext,
        payload: dict[str, Any],
        request: DeployRequest,
        service: DeploymentsService,
        credentials: Any,
    ) -> Any:
        """A deploy run step by step: the plan of each target stored on its deployment, then the first `deploy_step` queued."""
        chosen = strategy_of(request.strategy)
        config = chosen.validate(request.strategy_config)
        safety = validate_safety(request.safety)
        started = now()

        with auth.git_auth(credentials):
            version = service.release_of(ctx.registry_id, request.version)
            recorded = request.model_copy(update={"version": version})

            try:
                plans = service.plans(ctx.registry_id, request)
            except ActionPlatformError as e:
                self._record_deploy_failure(ctx, payload, recorded, started, str(e))
                ApprovalRequests(self.database, JobQueue(self.database)).fail(
                    payload.get("job_id"), f"the deploy could not start: {e}"
                )

                raise

        if not version:
            raise ActionPlatformError(
                "a deploy ships a release: pass the version to deploy"
            )

        if ctx.app is None or not payload.get("job_id"):
            raise ActionPlatformError("a deployment run step by step needs its app")

        with self.database.session() as db:
            records = DeploymentRecords(
                db,
                self.sealer,
                force_reason=request.forced_reason,
                skipped_gates=request.skip_gates,
            )
            actor = records.actor_name(payload.get("user_id"))
            rows = {
                row.target: row.id
                for row in records.record_start(
                    row_of(db, App, ctx.app.id),
                    self.configs.config_of(ctx.registry_id),
                    request.stage,
                    version,
                    payload["job_id"],
                    actor,
                    started,
                    request.target,
                )
            }

        base = {
            "path": payload.get("path"),
            "method": payload.get("method", "POST"),
            "body": {**(payload.get("body") or {}), "version": version},
            "registry_id": payload.get("registry_id"),
            "organization_id": payload.get("organization_id"),
            "app_id": payload.get("app_id"),
            "user_id": payload.get("user_id"),
        }
        with auth.git_auth(credentials):
            self._opened(ctx, payload, request, service, version)

        rollout = Rollout(self.database, JobQueue(self.database))
        started_rows = []

        for target, steps, operations in plans:
            if target not in rows:
                continue

            rollout.start(
                rows[target], chosen.id, config, safety, operations, steps, base, actor
            )
            started_rows.append(
                {"id": rows[target], "target": target, "steps": len(steps)}
            )

        approval = ApprovalRequests(
            self.database, JobQueue(self.database)
        ).for_deployment(payload.get("job_id"))

        return {
            "strategy": chosen.id,
            "version": version,
            "deployments": started_rows,
            **(
                {"approval": approval, "message": f"waiting for approval: {approval}"}
                if approval
                else {}
            ),
        }

    def migrate_name(self, payload: dict[str, Any]) -> Any:
        """Migrate name of one scope: its AWS targets deployed, checked and recorded under the app's own prefix, without the project, then the old resources deleted."""
        ctx = self.context(payload)
        app, organization = ctx.require_app(), ctx.require_organization()
        scope = str(ctx.body.get("stage") or "")
        self._frozen(ctx, payload, scope, None)
        credentials = self._host_credentials(ctx)
        migration = NameMigration(
            self.database,
            self.sealer,
            self.configs,
            lambda prefix: self._deploy_service(ctx, scope, credentials, prefix),
        )

        with self.database.session() as db:
            actor = DeploymentRecords(db, self.sealer).actor_name(
                payload.get("user_id")
            )

        with auth.git_auth(credentials):
            move = migration.run(
                app,
                organization.slug,
                scope,
                MigrationRun(payload["job_id"], actor, now()),
            )

        return asdict(move)

    def deploy_step(self, payload: dict[str, Any]) -> Any:
        """The current step of one deployment run step by step; it queues the next one itself."""
        ctx = self.context(payload)
        request = DeployRequest(**ctx.body)
        credentials = self._host_credentials(ctx)
        service = self._deploy_service(ctx, request.stage, credentials)
        rollout = Rollout(
            self.database,
            JobQueue(self.database),
            runner=lambda call: service.run_step(ctx.registry_id, call),
        )

        with auth.git_auth(credentials):
            result = rollout.advance(payload)

        approvals = ApprovalRequests(self.database, JobQueue(self.database))
        skipped = result.get("approval_skipped")

        if skipped:
            approvals.fail(skipped["job_id"], skipped["reason"])

        approvals.deployed(str(payload["deployment_id"]))

        return result

    def _scopes(self, app: App | None) -> list[dict]:
        if app is None:
            return []

        with self.database.session() as db:
            return [
                ScopeStore.as_toml(spec)
                for spec in ScopesService(db, self.configs).specs(
                    row_of(db, App, app.id)
                )
            ]

    def _record_deploy(
        self,
        ctx: JobContext,
        payload: dict[str, Any],
        request: DeployRequest,
        started: Any,
        results: list[dict],
    ) -> None:
        if ctx.app is None or not payload.get("job_id"):
            return

        with self.database.session() as db:
            records = DeploymentRecords(
                db,
                self.sealer,
                force_reason=request.forced_reason,
                skipped_gates=request.skip_gates,
            )
            records.record_platform(
                row_of(db, App, ctx.app.id),
                self.configs.config_of(ctx.registry_id),
                [DeployResult(**r) for r in results],
                request.stage,
                payload["job_id"],
                records.actor_name(payload.get("user_id")),
                started,
            )

    def _record_deploy_start(
        self,
        ctx: JobContext,
        payload: dict[str, Any],
        request: DeployRequest,
        started: Any,
    ) -> None:
        if ctx.app is None or not payload.get("job_id"):
            return

        with self.database.session() as db:
            records = DeploymentRecords(
                db,
                self.sealer,
                force_reason=request.forced_reason,
                skipped_gates=request.skip_gates,
            )
            records.record_start(
                row_of(db, App, ctx.app.id),
                self.configs.config_of(ctx.registry_id),
                request.stage,
                request.version,
                payload["job_id"],
                records.actor_name(payload.get("user_id")),
                started,
                request.target,
            )

    def _discard_deploy_start(self, ctx: JobContext, payload: dict[str, Any]) -> None:
        if ctx.app is None or not payload.get("job_id"):
            return

        with self.database.session() as db:
            DeploymentRecords(db, self.sealer).discard_start(
                row_of(db, App, ctx.app.id), payload["job_id"]
            )

    def _record_deploy_failure(
        self,
        ctx: JobContext,
        payload: dict[str, Any],
        request: DeployRequest,
        started: Any,
        error: str,
    ) -> None:
        if ctx.app is None or not payload.get("job_id"):
            return

        with self.database.session() as db:
            records = DeploymentRecords(
                db,
                self.sealer,
                force_reason=request.forced_reason,
                skipped_gates=request.skip_gates,
            )
            records.record_failure(
                row_of(db, App, ctx.app.id),
                self.configs.config_of(ctx.registry_id),
                request.stage,
                request.version,
                payload["job_id"],
                records.actor_name(payload.get("user_id")),
                started,
                error,
                request.target,
            )

    def destroy(self, payload: dict[str, Any]) -> Any:
        """Every stage's stack down, then the app off the platform — the job the web queues for a deletion with cloud cleanup."""
        ctx = self.context(payload)
        app, organization = ctx.require_app(), ctx.require_organization()
        identity = AppIdentity(self.database, self.sealer, settings.api.public_url)
        with auth.git_auth(self._host_credentials(ctx)):
            DeploymentsService(
                self.registry,
                identity=identity.minter(organization, app),
                **self._deploy_env(organization, app),
            ).destroy(ctx.registry_id)

        with self.database.session() as db:
            project = row_of(db, Project, app.project_id)

        removed, repositories = self._removal().app(
            organization, project, app, bool(ctx.body.get("repository"))
        )

        return {"removed": removed, "repositories": repositories}

    def destroy_scope(self, payload: dict[str, Any]) -> Any:
        """What one scope runs torn down — every deploy target serving it, or the one named — never while a freeze holds the scope, whenever the job runs."""
        ctx = self.context(payload)
        app, organization = ctx.require_app(), ctx.require_organization()
        scope = str(ctx.body.get("stage") or "")
        target = ctx.body.get("target") or None

        with self.database.session() as db:
            row = row_of(db, App, app.id)
            criticality = ScopesService(db, self.configs).get(row, scope).criticality
            FreezesService(db).keeps_up(row, organization.id, scope, criticality)

        credentials = self._host_credentials(ctx)
        service = self._deploy_service(ctx, scope, credentials)

        try:
            with auth.git_auth(credentials):
                service.delete(ctx.registry_id, target, scope)
        except NotImplementedError as e:
            raise ActionPlatformError(str(e)) from e

        return {"scope": scope, "target": target}

    def destroy_organization(self, payload: dict[str, Any]) -> Any:
        """Every app's stacks down, then the organization and everything it owned off the platform."""
        identity = AppIdentity(self.database, self.sealer, settings.api.public_url)
        body = payload.get("body") or {}

        with self.database.session() as db:
            organization = row_of(db, Organization, payload["organization_id"])
            repo = ProjectsRepository(db, self.sealer)
            apps = [
                app
                for project in repo.projects_of(organization.id)
                for app in repo.apps_of(project.id)
            ]

        for app in apps:
            try:
                with auth.git_auth(self._app_credentials(organization, app)):
                    DeploymentsService(
                        self.registry,
                        identity=identity.minter(organization, app),
                        **self._deploy_env(organization, app),
                    ).destroy(app.registry_id)
            except ActionPlatformError as e:
                log.warning("tear down of %s skipped: %s", app.name, e)

        with self.database.session() as db:
            return OrganizationRemoval(db, self.sealer, self.registry).delete(
                row_of(db, Organization, organization.id),
                str(payload.get("user_id")),
                str(body.get("confirm") or ""),
                bool(body.get("repository")),
            )

    def destroy_project(self, payload: dict[str, Any]) -> Any:
        """Each app's stacks down, then the project off the platform."""
        identity = AppIdentity(self.database, self.sealer, settings.api.public_url)

        with self.database.session() as db:
            organization = row_of(db, Organization, payload["organization_id"])
            project = row_of(db, Project, payload["project_id"])
            apps = list(ProjectsRepository(db, self.sealer).apps_of(project.id))

        for app in apps:
            with auth.git_auth(self._app_credentials(organization, app)):
                DeploymentsService(
                    self.registry,
                    identity=identity.minter(organization, app),
                    **self._deploy_env(organization, app),
                ).destroy(app.registry_id)

        removed, repositories = self._removal().project(
            organization, project, bool((payload.get("body") or {}).get("repository"))
        )

        return {"removed": removed, "repositories": repositories}

    def _removal(self) -> ProjectRemoval:
        return ProjectRemoval(
            self.database.session, self.sealer, AppService(self.registry)
        )

    def import_activity(self, payload: dict[str, Any]) -> dict[str, str | None]:
        """Releases and pull requests copied from the code host into the platform's tables; each write takes a short session and none is open while the host answers."""
        if not payload.get("app_id") or not payload.get("organization_id"):
            return {}

        organization_id, registry_id = (
            payload["organization_id"],
            payload["registry_id"],
        )
        repo = GitUrl(self._url_of(registry_id)).repo

        with self.database.session() as db:
            app = row_of(db, App, payload["app_id"])
            directory = IntegrationsDirectory(db, self.sealer)
            directory.relink_app_host(organization_id, app)
            creds = directory.for_app(organization_id, app)

        tags, problem = self._tags(registry_id, creds)
        errors = ActivityService(self.database.session).sync_all(
            app.id, creds, repo, tags=tags
        )
        errors["tags"] = problem
        errors["ci"] = self._import_ci(organization_id, app, repo) if repo else None
        errors["deployments"] = (
            self._import_deployments(organization_id, app, registry_id, repo)
            if repo
            else None
        )

        return errors

    def _import_after(self, payload: dict[str, Any]) -> str | None:
        """The activity import that follows work already done on the code host; its failure is logged and returned, never raised."""
        try:
            errors = self.import_activity(payload)
        except Exception as e:
            log.exception("activity import after the job failed")

            return f"activity import failed: {e}"

        failed = [f"{k}: {v}" for k, v in errors.items() if v]

        return f"activity import incomplete ({'; '.join(failed)})" if failed else None

    def _url_of(self, registry_id: str) -> str:
        try:
            return self.registry.get(registry_id).url
        except ActionPlatformError:
            return ""

    def _tags(
        self, registry_id: str, creds: Credentials | None
    ) -> tuple[list[dict[str, Any]] | None, str | None]:
        with auth.git_auth(SourceCredentials(**creds.as_dict()) if creds else None):
            try:
                return SnapshotService(self.registry, self.configs).releases(
                    registry_id
                ), None
            except ActionPlatformError as e:
                return None, str(e)

    def _import_ci(self, organization_id: str, app: App, repo: str) -> str | None:
        try:
            targets = self.configs.config_of(app.registry_id).targets
        except ActionPlatformError:
            targets = []

        try:
            sync_runs(
                self.database.session, self.sealer, organization_id, app, repo, targets
            )
        except ActionPlatformError as e:
            return str(e)

        return None

    def _import_deployments(
        self, organization_id: str, app: App, registry_id: str, repo: str
    ) -> str | None:
        try:
            observed = sync_observed(
                self.database.session,
                self.sealer,
                organization_id,
                app,
                self.configs.config_of(registry_id),
                repo,
            )
        except ActionPlatformError as e:
            return str(e)

        return "; ".join(f"{k}: {v}" for k, v in observed.items() if v) or None

    def import_organization(self, payload: dict[str, Any]) -> Any:
        """Run the import, then leave its `organization.imported` audit event: the counts it brought, or why it failed."""
        try:
            summary, added = self._import_organization(payload)
        except Exception as e:
            if not retried(e, payload):
                self._imported(payload, outcome="failed", error=redact(str(e))[:500])

            raise

        self._protect(payload["organization_id"], added)
        self._repo_defaults(payload["organization_id"], added)
        self._imported(
            payload,
            outcome="succeeded",
            counts={k: len(v) for k, v in summary.items() if isinstance(v, list)},
        )

        return summary

    def _imported(self, payload: dict[str, Any], **details: Any) -> None:
        try:
            with self.database.session() as db:
                AuditTrail(db).record(
                    payload["organization_id"],
                    AuditKind.ORGANIZATION_IMPORTED,
                    payload.get("inviter_id"),
                    str(payload.get("organization") or ""),
                    host_id=payload.get("host_id"),
                    **details,
                )
        except Exception:
            log.warning("recording the import's audit event", exc_info=True)

    def _repo_defaults(self, organization_id: str, apps: list[tuple[str, str]]) -> None:
        try:
            defaults = RepoDefaults(self.database, self.sealer, organization_id)

            for _, registry_id in apps:
                defaults.apply(self.registry.get(registry_id).url)
        except Exception:
            log.warning(
                "default repository settings of the imported apps", exc_info=True
            )

    def _protect(self, organization_id: str, apps: list[tuple[str, str]]) -> None:
        try:
            ProtectionSweep(self.database, JobQueue(self.database)).added(
                organization_id, apps
            )
        except Exception:
            log.warning("queueing protection of the imported apps", exc_info=True)

    def _import_organization(
        self, payload: dict[str, Any]
    ) -> tuple[dict[str, Any], list[tuple[str, str]]]:
        with self.database.session() as db:
            writes = ImportDirectory(db, self.sealer)
            creds = writes.credentials_for(
                payload["organization_id"], payload["host_id"]
            )

            if creds is None:
                raise ActionPlatformError("the host has no credentials any more")

            importer = OrganizationImport(
                writes, payload["organization_id"], self.registry, self.invites
            )
            summary = importer.run(
                creds,
                payload["host_id"],
                payload["inviter_id"],
                payload["organization"],
                payload.get("repositories") or [],
                payload.get("teams") or [],
                payload.get("people") or [],
                payload.get("role") or "developer",
                payload.get("project_id") or None,
                {
                    p["number"]: p.get("project_id") or None
                    for p in payload.get("projects") or []
                },
                payload.get("roles") or {},
                payload.get("people_roles") or {},
            )

        return summary, importer.added

    def install(self, payload: dict[str, Any]) -> Any:
        """Install the platform on a project's apps: a plan per app on a dry run, else a pull request per repository."""
        body = payload.get("body") or {}

        return BulkInstall(self.database, self.sealer, self.registry).run(
            payload["organization_id"],
            payload["project_id"],
            list(body.get("apps") or []),
            InstallOptions(
                type=body.get("type") or "web",
                ci=body.get("ci") or None,
                language=body.get("language") or None,
                code=body.get("code") or "platform",
                dry_run=bool(body.get("dry_run", True)),
                chosen=frozenset(body.get("chosen") or ()),
            ),
            dict(body.get("overrides") or {}),
        )

    def change_run(self, payload: dict[str, Any]) -> Any:
        """A change run's start, or a check of one waiting on CI, a release or a deploy."""
        return ChangeFlow(
            self.database,
            self.sealer,
            self.registry,
            JobQueue(self.database),
            self.configs,
        ).run(payload)

    def ai_task(self, payload: dict[str, Any]) -> Any:
        """One AI task on one app: a proposal stored for review, never a change to the repository."""
        return AiTasks(self.database, self.sealer, self.registry).run(payload)


register(Kind.SYNC, lambda s: JobHandlers.of(s).sync)
register(Kind.DESTROY_ORGANIZATION, lambda s: JobHandlers.of(s).destroy_organization)
register(Kind.READINESS, lambda s: JobHandlers.of(s).readiness)
register(Kind.RELEASE, lambda s: JobHandlers.of(s).release, locks=(WORKSPACE,))
register(Kind.DEPLOY, lambda s: JobHandlers.of(s).deploy, locks=(DEPLOY,))
register(Kind.MERGE, lambda s: JobHandlers.of(s).merge)
register(Kind.PUSH, lambda s: JobHandlers.of(s).push)
register(Kind.DEPLOY_STEP, lambda s: JobHandlers.of(s).deploy_step, locks=(DEPLOY,))
register(Kind.MIGRATE_NAME, lambda s: JobHandlers.of(s).migrate_name, locks=(DEPLOY,))
register(Kind.DESTROY, lambda s: JobHandlers.of(s).destroy, locks=(WORKSPACE,))
register(Kind.DESTROY_PROJECT, lambda s: JobHandlers.of(s).destroy_project)
register(Kind.DESTROY_SCOPE, lambda s: JobHandlers.of(s).destroy_scope, locks=(DEPLOY,))
register(Kind.IMPORT, lambda s: JobHandlers.of(s).import_activity)
register(Kind.IMPORT_ORGANIZATION, lambda s: JobHandlers.of(s).import_organization)
register(Kind.IMPORT_GITHUB, lambda s: JobHandlers.of(s).import_organization)
register(Kind.INSTALL, lambda s: JobHandlers.of(s).install, locks=(WORKSPACE,))
register(Kind.PROTECTION, lambda s: JobHandlers.of(s).protection, locks=(PROTECTION,))
register(Kind.PROTECTION_SWEEP, lambda s: JobHandlers.of(s).protection_sweep)
register(Kind.SYNC_SWEEP, lambda s: JobHandlers.of(s).sync_sweep)
register(Kind.DEPLOYMENTS_SYNC, lambda s: JobHandlers.of(s).deployments_sync)
register(Kind.RETENTION_SWEEP, lambda s: JobHandlers.of(s).retention_sweep)
register(
    Kind.SECURITY_SCAN, lambda s: JobHandlers.of(s).security_scan, locks=(SECURITY,)
)
register(Kind.SECURITY_FIX, lambda s: JobHandlers.of(s).security_fix, locks=(SECURITY,))
register(Kind.SECURITY_SWEEP, lambda s: JobHandlers.of(s).security_sweep)
register(Kind.AI_FIX, lambda s: JobHandlers.of(s).ai_fix)
register(Kind.BACK_MERGE, lambda s: JobHandlers.of(s).back_merge)
register(Kind.CONNECTION_CHECK, lambda s: JobHandlers.of(s).connection_check)
register(Kind.CONNECTION_SWEEP, lambda s: JobHandlers.of(s).connection_sweep)
register(Kind.HEALTH_SWEEP, lambda s: JobHandlers.of(s).health_sweep)
register(Kind.AI_TASK, lambda s: JobHandlers.of(s).ai_task)
register(Kind.CHANGE_RUN, lambda s: JobHandlers.of(s).change_run)
register_governance_jobs()
register_live_jobs()
register_agents_jobs()
