"""Deployment records: what the worker shipped, what the observed executors' pipelines shipped, and whether each version is really at its destination."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from action_platform.abc.ci_runner import CIRunner
from action_platform.core.config import Config
from action_platform.core.context import DeployResult, Run
from action_platform.core.exception import ActionPlatformError, ProviderError
from action_platform.core.targets import STALE_AFTER, TargetSpec, version_from_ref
from action_platform.providers.ci import build_ci_runner
from app.core.auth.crypto import Sealer
from app.core.db import DbSession
from app.core.db.database import Sessions, within
from app.core.db.models import App, Deployment, User
from app.core.shared import people
from app.core.shared.clock import now
from app.repositories.ci import CiRunStore
from app.repositories.deployments import (
    DeploymentHistory,
    DeploymentRows,
    VerificationStore,
)
from app.repositories.pagination import paginate
from app.repositories.releases.store import ReleaseStore
from app.schemas.deployments import (
    DeploymentRow,
    Deployments,
    DeploymentsPage,
    RecordDeploymentRequest,
    ScopeSummary,
    TargetRow,
    Traffic,
)
from app.services.deployments.traffic import traffics
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.workspace.app_context import AppContext

LIMIT = 50
LISTED = 200
IN_FLIGHT = ("queued", "running")

RUN_STATUS = {
    "queued": "queued",
    "running": "running",
    "success": "success",
    "failure": "failure",
    "unstable": "failure",
    "aborted": "failure",
    "unknown": "failure",
}


def _status_of(result: DeployResult) -> str:
    if not result.ok:
        return "failure"

    return "unverified" if result.verified is False else "success"


def _naive(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        return moment

    return moment.astimezone(timezone.utc).replace(tzinfo=None)


def is_stale(row: Deployment, limits: dict[str, int], at: datetime) -> bool:
    """Whether `row` is still queued or running past its target's `stale_after` minutes, counted from its start, else from its last sync."""
    since = row.started_at or row.synced_at

    if row.status not in IN_FLIGHT or since is None:
        return False

    limit = timedelta(minutes=limits.get(row.target, STALE_AFTER))

    return _naive(at) - _naive(since) > limit


class DeploymentRecords:
    def __init__(
        self,
        db: DbSession,
        sealer: Sealer | None,
        context: AppContext | None = None,
        force_reason: str | None = None,
        skipped_gates: list[str] | None = None,
    ) -> None:
        self.db = db
        self.sealer = sealer
        self.directory = IntegrationsDirectory(db, sealer)
        self.releases = ReleaseStore(db)
        self.context = context
        self.force_reason = force_reason
        self.skipped_gates = list(skipped_gates or [])

    def _context(self) -> AppContext:
        if self.context is None:
            raise ProviderError("deployments need the app's workspace")

        return self.context

    def targets(self, app: App) -> list[TargetRow]:
        return [
            TargetRow(
                name=t.name,
                kind=t.kind,
                run_by=t.run_by,
                stages=list(t.stages),
                workflow=t.workflow or None,
                job=t.job or None,
            )
            for t in self._context().config_of(app).targets
        ]

    def page(
        self,
        app: App,
        error: str | None = None,
        page: int | None = None,
        per: int = 10,
        limit: int | None = None,
        stage: str | None = None,
        target: str | None = None,
    ) -> Deployments | DeploymentsPage:
        """The app's targets, the newest deployment of each target and scope, and its deployments newest first, of `stage` and `target` when named: the latest `limit` (at most `LISTED`), or page `page` of them."""
        history = DeploymentHistory.of_app(app.id, stage, target)
        latest = min(max(limit or LISTED, 1), LISTED)
        found = paginate(
            self.db, history if page is not None else history.limit(latest), page, per
        )
        traffic = traffics(self.db, found.items)
        limits = self.limits(app)
        at = now()
        rows = [self.row(r, traffic.get(r.id), limits, at) for r in found.items]
        targets = self.targets(app)
        summary = self.summary(app, limits, at, stage, target)

        if page is None:
            return Deployments(
                targets=targets, summary=summary, deployments=rows, error=error
            )

        return DeploymentsPage(
            targets=targets,
            summary=summary,
            deployments=rows,
            error=error,
            total=found.total,
            page=found.page,
            per=found.per,
        )

    def summary(
        self,
        app: App,
        limits: dict[str, int],
        at: datetime,
        stage: str | None = None,
        target: str | None = None,
    ) -> list[ScopeSummary]:
        """Per target and scope: its newest deployment and the release that last shipped there."""
        history = DeploymentHistory(self.db)
        live = {
            (r.target, r.stage): r
            for r in history.latest_per_scope(app.id, stage, target, shipped=True)
        }
        found = []

        for row in history.latest_per_scope(app.id, stage, target):
            shipped = live.get((row.target, row.stage))
            found.append(
                ScopeSummary(
                    target=row.target,
                    stage=row.stage,
                    id=row.id,
                    version=row.version,
                    status=row.status,
                    executor=row.executor,
                    stale=is_stale(row, limits, at),
                    started_at=row.started_at,
                    finished_at=row.finished_at,
                    live_version=shipped.version if shipped else None,
                    live_at=(shipped.finished_at or shipped.started_at)
                    if shipped
                    else None,
                )
            )

        return found

    def limits(self, app: App) -> dict[str, int]:
        """target name → the minutes its deployments may stay queued or running."""
        return {t.name: t.stale_after for t in self._context().config_of(app).targets}

    @staticmethod
    def row(
        found: Deployment,
        traffic: dict[str, Any] | None,
        limits: dict[str, int] | None = None,
        at: datetime | None = None,
    ) -> DeploymentRow:
        row = DeploymentRow.model_validate(found, from_attributes=True)
        row.stale = is_stale(found, limits or {}, at or now())

        if traffic is not None:
            row.traffic = Traffic.model_validate(traffic)

        return row

    def sync(self, organization_id: str, app: App) -> dict[str, str | None]:
        ctx = self._context()

        return self.sync_observed(
            organization_id, app, ctx.config_of(app), ctx.repo_of(app)
        )

    def record(
        self, app: App, body: RecordDeploymentRequest, actor: str | None
    ) -> Deployment:
        config = self._context().config_of(app)
        row = self.record_manual(
            app,
            config,
            body.target,
            body.version,
            body.stage,
            body.url,
            body.sha,
            body.ok,
            actor,
        )
        self.verify(app, config)

        return row

    def _upsert(
        self,
        app: App,
        spec: TargetSpec,
        executor: str,
        external_ref: str,
        **fields: Any,
    ) -> Deployment:
        row = DeploymentRows(self.db).by_ref(app.id, spec.name, executor, external_ref)

        if row is None:
            row = Deployment(
                id=str(uuid.uuid4()),
                app_id=app.id,
                target=spec.name,
                kind=spec.kind,
                executor=executor,
                external_ref=external_ref,
            )
            self.db.add(row)

        for key, value in fields.items():
            setattr(row, key, value)

        if self.force_reason:
            row.force_reason = self.force_reason

        if self.skipped_gates:
            row.skipped_gates = json.dumps(self.skipped_gates)

        if row.version:
            row.release_id = self.releases.for_version(
                app.id, spec.component, row.version, row.sha
            ).id

        row.synced_at = now()
        self.db.flush()

        return row

    def record_platform(
        self,
        app: App,
        config: Config,
        results: list[DeployResult],
        stage: str | None,
        job_id: str,
        actor: str | None,
        started_at: datetime,
    ) -> list[Deployment]:
        """One row per target the worker shipped to in this job."""
        specs = {t.name: t for t in config.targets}
        rows = []

        for result in results:
            spec = specs.get(result.target) or TargetSpec(result.target, result.target)
            rows.append(
                self._upsert(
                    app,
                    spec,
                    "platform",
                    job_id,
                    stage=result.stage or stage,
                    version=result.version,
                    status=_status_of(result),
                    job_id=job_id,
                    url=result.url,
                    actor=actor,
                    error=result.error,
                    started_at=started_at,
                    finished_at=now(),
                    verified_at=now() if result.verified else None,
                )
            )

        return rows

    def record_start(
        self,
        app: App,
        config: Config,
        stage: str | None,
        version: str | None,
        job_id: str,
        actor: str | None,
        started_at: datetime,
        target: str | None = None,
    ) -> list[Deployment]:
        """The worker's deploy is about to run: one `running` row per platform target it will ship to (`target` alone when named), when the version is known, so the deployment exists before anything is followed."""
        if not version:
            return []

        return [
            self._upsert(
                app,
                spec,
                "platform",
                job_id,
                stage=stage,
                version=version.lstrip("v"),
                status="running",
                job_id=job_id,
                actor=actor,
                error=None,
                started_at=started_at,
                finished_at=None,
            )
            for spec in self._shipping(config, stage, target)
        ]

    @staticmethod
    def _shipping(
        config: Config, stage: str | None, target: str | None = None
    ) -> list[TargetSpec]:
        return [
            spec
            for spec in config.targets
            if (spec.platform or spec.dispatched)
            and (not stage or spec.serves(stage))
            and (target is None or spec.name == target)
        ]

    def discard_start(self, app: App, job_id: str) -> None:
        """The worker's deploy was refused before it shipped anything: the rows `record_start` opened go, so no failure stays behind."""
        DeploymentRows(self.db).drop_running(app.id, "platform", job_id)

    def record_failure(
        self,
        app: App,
        config: Config,
        stage: str | None,
        version: str | None,
        job_id: str,
        actor: str | None,
        started_at: datetime,
        error: str,
        target: str | None = None,
    ) -> None:
        """The worker's deploy raised before any target answered: one failure per platform target, when the version is known."""
        if not version:
            return

        for spec in self._shipping(config, stage, target):
            self._upsert(
                app,
                spec,
                "platform",
                job_id,
                stage=stage,
                version=version.lstrip("v"),
                status="failure",
                job_id=job_id,
                actor=actor,
                error=error[:4000],
                started_at=started_at,
                finished_at=now(),
            )

    def record_manual(
        self,
        app: App,
        config: Config,
        target: str,
        version: str,
        stage: str | None,
        url: str | None,
        sha: str | None,
        ok: bool,
        actor: str | None,
    ) -> Deployment:
        spec = next((t for t in config.targets if t.name == target), None)

        if spec is None:
            raise ProviderError(f"no deploy target named {target!r}")

        clean = version_from_ref(version, spec.component) or version.lstrip("v")
        moment = now()

        return self._upsert(
            app,
            spec,
            "manual",
            f"{clean}:{stage or ''}:{moment.isoformat()}",
            stage=stage,
            version=clean,
            sha=sha,
            status="success" if ok else "failure",
            url=url,
            actor=actor,
            started_at=moment,
            finished_at=moment,
        )

    def runner(
        self, organization_id: str, app: App, spec: TargetSpec, repo: str
    ) -> tuple[CIRunner, str]:
        if spec.run_by == "github_actions":
            creds = self.directory.for_app(organization_id, app)

            if creds is None or creds.kind != "github":
                raise ProviderError(
                    f"{spec.name}: run by GitHub Actions, but the app has no GitHub source host"
                )

            return (
                build_ci_runner(
                    "github_actions",
                    repo=repo,
                    token=creds.token,
                    base_url=creds.base_url,
                ),
                spec.workflow,
            )

        if spec.server:
            creds = self.directory.ci_credentials_for(organization_id, app.ci_host_id)

            if creds is None or creds.kind != spec.run_by:
                raise ProviderError(
                    f"{spec.name}: run by {spec.run_by}, but the app is not connected to a {spec.run_by} server"
                )

            if not spec.job:
                raise ProviderError(f"{spec.name}: a {spec.run_by} target needs a job")

            return (
                build_ci_runner(
                    spec.run_by,
                    base_url=creds.base_url,
                    token=creds.token,
                    username=creds.username,
                ),
                spec.job,
            )

        raise ProviderError(
            f"{spec.name}: nothing to observe for run_by {spec.run_by!r}"
        )

    def _ci_run_id(
        self, app_id: str, source: str, number: int, url: str | None = None
    ) -> str | None:
        return CiRunStore(self.db).id_of(app_id, source, number, url)

    def sync_observed(
        self, organization_id: str, app: App, config: Config, repo: str
    ) -> dict[str, str | None]:
        return sync_observed(
            within(self.db), self.sealer, organization_id, app, config, repo
        )

    def store_observed(
        self, app: App, spec: TargetSpec, source: str, runs: list[Run]
    ) -> None:
        for run in runs:
            self._from_run(app, spec, source, run)

        self._drop_unserved(app, spec)

    def _from_run(
        self, app: App, spec: TargetSpec, source: str, run: Run
    ) -> Deployment | None:
        version = spec.run_version(run.branch, run.params)
        stage = spec.run_stage(run.params)

        if version is None or (stage is not None and not spec.serves(stage)):
            return None

        if spec.dispatched and self._shipped(app, spec, version, stage):
            self._drop_observed_copy(app, spec, f"{source}:{run.number}")
            return None

        finished = (
            run.started_at + timedelta(milliseconds=run.duration_ms)
            if run.started_at and run.duration_ms
            else None
        )

        return self._upsert(
            app,
            spec,
            spec.run_by,
            f"{source}:{run.number}",
            stage=stage,
            version=version,
            sha=run.sha,
            status=RUN_STATUS.get(run.status, "failure"),
            ci_run_id=self._ci_run_id(app.id, source, run.number, run.url),
            url=run.url,
            actor=run.trigger,
            started_at=run.started_at,
            finished_at=finished,
        )

    def _shipped(
        self, app: App, spec: TargetSpec, version: str, stage: str | None
    ) -> bool:
        return DeploymentRows(self.db).shipped_by_platform(
            app.id, spec.name, version, stage
        )

    def _drop_observed_copy(self, app: App, spec: TargetSpec, ref: str) -> None:
        DeploymentRows(self.db).drop(app.id, spec.name, spec.run_by, ref)

    def _drop_unserved(self, app: App, spec: TargetSpec) -> None:
        """Rows an earlier sync recorded for runs of a stage the target does not serve."""
        if not spec.stages:
            return

        DeploymentRows(self.db).drop_outside(
            app.id, spec.name, spec.run_by, spec.stages
        )

    def verify(self, app: App, config: Config) -> None:
        verify(within(self.db), self.sealer, app, config)

    def actor_name(self, user_id: str | None) -> str | None:
        if not user_id:
            return None

        return people.label(self.db.get(User, user_id))


def sync_observed(
    sessions: Sessions,
    sealer: Sealer | None,
    organization_id: str,
    app: App,
    config: Config,
    repo: str,
) -> dict[str, str | None]:
    """Each observed target's runs that shipped a release become deployments — except the runs a platform deploy started, which that deploy recorded; then every success not yet verified is asked at the destination. No session is open while a runner answers."""
    errors: dict[str, str | None] = {}

    for spec in config.targets:
        if spec.platform or spec.run_by == "manual":
            continue

        try:
            with sessions() as db:
                runner, job = DeploymentRecords(db, sealer).runner(
                    organization_id, app, spec, repo
                )

            runs = runner.runs(job, LIMIT)
        except ActionPlatformError as e:
            errors[spec.name] = str(e)
            continue

        with sessions() as db:
            DeploymentRecords(db, sealer).store_observed(app, spec, runner.name, runs)

        errors[spec.name] = None

    verify(sessions, sealer, app, config)

    return errors


def verify(sessions: Sessions, sealer: Sealer | None, app: App, config: Config) -> None:
    """The deployments not verified yet are asked at their destination; a yes becomes `verified`. No session is open while a destination answers."""
    with sessions() as db:
        pending = VerificationStore(db).pending(app.id)

    found = at_destination(pending, config)

    with sessions() as db:
        VerificationStore(db).confirm(found)


def at_destination(pending: list[Deployment], config: Config) -> dict[str, str | None]:
    """deployment id → the url it answers at, for each of `pending` its target finds."""
    targets: dict[str, Any] = {}
    found: dict[str, str | None] = {}

    for row in pending:
        if row.target not in targets:
            try:
                targets[row.target] = config.target(row.target)
            except ActionPlatformError:
                targets[row.target] = None

        target = targets[row.target]

        if target is None:
            continue

        try:
            there = target.verify(row.version, row.stage)
        except (NotImplementedError, ActionPlatformError):
            continue

        if there:
            found[row.id] = target.url(row.version, row.stage)

    return found
