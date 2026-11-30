"""Migrate name: a scope whose AWS resources carry `ap-<org>-<project>-<app>` moved to the app's own prefix, without the project, as a rollout. Each AWS target's current release is deployed under the new name and checked, that deployment becomes what the platform records for the target and scope, and only then are the old resources deleted and the scope taken out of `aws_legacy_prefix`. Old resources that hold data or own a custom domain refuse it."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime

from action_platform.core.context import DeployResult
from action_platform.core.naming import aws_app_prefix
from action_platform.core.targets import TargetSpec
from action_platform.runtime.logging import emit
from app.core.auth.crypto import Sealer
from app.core.db.database import Database
from app.core.db.models import App
from app.core.errors import Conflict, Invalid
from app.repositories.base import row_of
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.deployments import (
    AwsLegacyPrefixes,
    DeploymentRows,
    RolloutStore,
)
from app.schemas import DeployRequest
from app.services.deployments.records import DeploymentRecords
from app.services.deployments.service import DeploymentsService

AWS_KINDS = ("aws/lambda", "aws/amplify")
DOMAINS = "domains"
RESOURCES = "resources"
STATEFUL = frozenset(
    {
        "AWS::DynamoDB::Table",
        "AWS::DynamoDB::GlobalTable",
        "AWS::S3::Bucket",
        "AWS::SQS::Queue",
        "AWS::Kinesis::Stream",
        "AWS::CloudFormation::Stack",
    }
)
STATEFUL_FAMILIES = ("AWS::RDS::", "AWS::EFS::", "AWS::ElastiCache::")
MISSING = "missing"
EVENT = "migrate_name"

Services = Callable[[str], DeploymentsService]


@dataclass
class TargetMove:
    target: str
    kind: str
    version: str
    old: dict[str, str] = field(default_factory=dict)
    url: str | None = None


@dataclass
class NameMove:
    scope: str
    old_prefix: str
    new_prefix: str
    targets: list[TargetMove]
    dry_run: bool = True


@dataclass(frozen=True)
class MigrationRun:
    job_id: str
    actor: str | None
    started_at: datetime


class NameMigration:
    def __init__(
        self,
        database: Database,
        sealer: Sealer | None,
        configs: ConfigStore,
        services: Services,
    ) -> None:
        self.database = database
        self.sealer = sealer
        self.configs = configs
        self.services = services

    def plan(self, app: App, organization: str, scope: str) -> NameMove:
        """What Migrate name would do to `scope`; refused, with the reason, when it cannot do it safely."""
        with self.database.session() as db:
            old = AwsLegacyPrefixes(db).of_scope(app.id, scope)

        if old is None:
            raise Invalid(
                f"{scope} already uses the readable names: only a scope whose AWS resources were made under ap-<org>-<project>-<app> is migrated"
            )

        new = aws_app_prefix(organization, app.name)

        if new == old:
            raise Invalid(f"{scope} already uses {new}")

        legacy = self.services(old)
        targets = [
            self._move(app, legacy, spec, scope) for spec in self._targets(app, scope)
        ]

        return NameMove(scope, old, new, targets)

    def run(
        self, app: App, organization: str, scope: str, run: MigrationRun
    ) -> NameMove:
        """Migrate `scope`: deploy, check and record every target under the new name, then delete the old resources. Nothing old is touched unless every target passed."""
        move = self.plan(app, organization, scope)
        move.dry_run = False
        emit(f"migrate name: {scope} from {move.old_prefix} to {move.new_prefix}")
        self._record_start(app, move, run)
        readable = self.services(move.new_prefix)

        try:
            results = [self._deploy(readable, app, scope, t) for t in move.targets]
        except Exception as e:
            self._record_failure(app, move, run, str(e))

            raise

        self._record(app, move, run, results)
        failed = next((r for r in results if not r.ok), None)

        if failed is not None:
            raise Conflict(
                f"{failed.target} under {move.new_prefix} failed: {failed.error}; the resources under {move.old_prefix} still serve {scope} and were not touched"
            )

        self._delete_old(app, move)

        return move

    def _targets(self, app: App, scope: str) -> list[TargetSpec]:
        specs = [
            spec
            for spec in self.configs.config_of(app.registry_id).targets
            if spec.kind in AWS_KINDS and spec.serves(scope)
        ]

        if not specs:
            raise Invalid(f"no aws/lambda or aws/amplify target serves {scope}")

        observed = next((s for s in specs if not s.platform), None)

        if observed is not None:
            raise Invalid(
                f"{observed.name} is deployed by {observed.run_by}: only a target the platform deploys is migrated"
            )

        return specs

    def _move(
        self, app: App, legacy: DeploymentsService, spec: TargetSpec, scope: str
    ) -> TargetMove:
        with self.database.session() as db:
            current = DeploymentRows(db).current(app.id, spec.name, scope)
            version = current.version if current else None

        if not version:
            raise Invalid(
                f"no release of {spec.name} is recorded in {scope}: deploy one first"
            )

        found = next(iter(legacy.diagnose(app.registry_id, scope, spec.name)), {})
        details = dict(found.get("details") or {})

        if found.get("status") != MISSING:
            refuse_owned_domains(spec.name, scope, details)
            refuse_stateful(spec.name, scope, details)

        details.pop(DOMAINS, None)
        details.pop(RESOURCES, None)

        return TargetMove(spec.name, spec.kind, version, old=details)

    def _deploy(
        self,
        readable: DeploymentsService,
        app: App,
        scope: str,
        target: TargetMove,
    ) -> DeployResult:
        emit(f"migrate name: deploying {target.target} {target.version} to {scope}")
        rows = readable.deploy(
            app.registry_id,
            DeployRequest(
                stage=scope, dry_run=False, version=target.version, target=target.target
            ),
        )
        row = next(r for r in rows if r["target"] == target.target)
        result = DeployResult(**row)

        if not result.ok:
            return result

        found = next(iter(readable.diagnose(app.registry_id, scope, target.target)), {})
        url = result.url or found.get("url")

        if not found.get("ok"):
            return replace(
                result,
                ok=False,
                error=f"the new resources are {found.get('status') or 'not healthy'}",
            )

        if not url:
            return replace(
                result,
                ok=False,
                error="the new resources report no URL, so their health cannot be checked",
            )

        target.url = url

        return replace(result, url=url)

    def _delete_old(self, app: App, move: NameMove) -> None:
        legacy = self.services(move.old_prefix)

        for target in move.targets:
            emit(f"migrate name: deleting {target.target} under {move.old_prefix}")

            try:
                legacy.delete(app.registry_id, target.target, move.scope)
            except Exception as e:
                raise Conflict(
                    f"{move.scope} is served and recorded under {move.new_prefix}, but deleting {target.target} under {move.old_prefix} failed: {e}; run Migrate name again to delete it"
                ) from e

        with self.database.session() as db:
            AwsLegacyPrefixes(db).drop(app.id, move.scope)

    def _record_start(self, app: App, move: NameMove, run: MigrationRun) -> None:
        with self.database.session() as db:
            records = DeploymentRecords(db, self.sealer)
            config = self.configs.config_of(app.registry_id)

            for target in move.targets:
                records.record_start(
                    row_of(db, App, app.id),
                    config,
                    move.scope,
                    target.version,
                    run.job_id,
                    run.actor,
                    run.started_at,
                    target.target,
                )

    def _record_failure(
        self, app: App, move: NameMove, run: MigrationRun, error: str
    ) -> None:
        with self.database.session() as db:
            records = DeploymentRecords(db, self.sealer)
            config = self.configs.config_of(app.registry_id)

            for target in move.targets:
                records.record_failure(
                    row_of(db, App, app.id),
                    config,
                    move.scope,
                    target.version,
                    run.job_id,
                    run.actor,
                    run.started_at,
                    error,
                    target.target,
                )

    def _record(
        self, app: App, move: NameMove, run: MigrationRun, results: list[DeployResult]
    ) -> None:
        with self.database.session() as db:
            rows = DeploymentRecords(db, self.sealer).record_platform(
                row_of(db, App, app.id),
                self.configs.config_of(app.registry_id),
                results,
                move.scope,
                run.job_id,
                run.actor,
                run.started_at,
            )
            events = RolloutStore(db)

            for row in rows:
                events.event(
                    row,
                    EVENT,
                    f"Migrate name: {move.old_prefix} to {move.new_prefix}",
                    row.error,
                    run.actor,
                )


def refuse_owned_domains(target: str, scope: str, details: dict[str, str]) -> None:
    """Conflict when the old resources own a custom domain, or when the target cannot say whether they do."""
    if DOMAINS not in details:
        raise Conflict(
            f"{target} does not say which custom domains its old resources own: update its plugin, and for aws/amplify the AWS connect stack, before migrating {scope}"
        )

    owned = [d for d in details[DOMAINS].split(",") if d]

    if owned:
        raise Conflict(
            f"the old resources of {target} in {scope} own the custom domain {', '.join(owned)}: deleting them would take it down, so the name is not migrated"
        )


def refuse_stateful(target: str, scope: str, details: dict[str, str]) -> None:
    """Conflict when deleting the old resources would delete data, or when the target cannot say what they are."""
    if RESOURCES not in details:
        raise Conflict(
            f"{target} does not say which resources deleting its old ones removes: update its plugin before migrating {scope}"
        )

    found = [t for t in details[RESOURCES].split(",") if stateful(t)]

    if found:
        raise Conflict(
            f"the old resources of {target} in {scope} hold data ({', '.join(found)}): deleting them would lose it, so the name is not migrated"
        )


def stateful(resource_type: str) -> bool:
    """A CloudFormation type that keeps data of its own, or a nested stack whose resources are not listed."""
    return resource_type in STATEFUL or resource_type.startswith(STATEFUL_FAMILIES)


def legacy_names(
    spec: TargetSpec, scopes: list[str], legacy: dict[str, str]
) -> list[str]:
    """The scopes of `scopes` the target serves whose AWS resources still carry the old prefix: the ones Migrate name moves."""
    if spec.kind not in AWS_KINDS:
        return []

    return [s for s in scopes if s in legacy and spec.serves(s)]
