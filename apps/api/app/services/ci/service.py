"""Runs of an app's CI job, imported into the `ci_run` table so the page reads the database, not the server."""

from __future__ import annotations

import contextlib
from collections.abc import Sequence

from action_platform.abc.ci_runner import CIRunner
from action_platform.core.context import Run
from action_platform.core.exception import (
    ActionPlatformError,
    ConfigError,
    ProviderError,
)
from action_platform.core.flow.gitflow import current as gitflow_rules
from action_platform.core.targets import EMBEDDED_EXECUTORS, TargetSpec, parse_targets
from action_platform.providers.ci import build_ci_runner, embedded_ci_kind
from app.core.auth.crypto import Sealer
from app.core.db import DbSession
from app.core.db.database import Sessions, within
from app.core.db.models import App
from app.core.errors import Forbidden
from app.repositories.activity import PullRequestStore
from app.repositories.ci import CiRunStore
from app.schemas.ci import CiLink, CiRunRow, CiRuns
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.workspace.app_context import AppContext

LIMIT = 50
WHOLE_PIPELINE = ("gitlab_ci", "bitbucket_pipelines")
WORKFLOWS = ".github/workflows/"


class CiService:
    def __init__(
        self,
        db: DbSession,
        sealer: Sealer | None,
        context: AppContext | None = None,
    ) -> None:
        self.db = db
        self.sealer = sealer
        self.directory = IntegrationsDirectory(db, sealer)
        self.context = context

    def link(self, organization_id: str, app: App) -> CiLink:
        return CiLink(
            kind=self.kind_of(organization_id, app),
            ci_host_id=app.ci_host_id,
            job=app.ci_job or "",
            deploys=self.deploys(organization_id, app),
        )

    def deploys(self, organization_id: str, app: App) -> bool:
        """Whether a run of the app's CI job may deploy: a CI deploy target runs the same job or workflow, or the same pipeline of a CI that runs one per repository; an unreadable `[deploy]` counts as deploying."""
        if self.context is None:
            return False

        deploy = (self.context.configs.get(app.registry_id) or {}).get("deploy") or {}

        try:
            specs = parse_targets(deploy)
        except ConfigError:
            return True

        job = _job_name(app.ci_job)
        kind = self.kind_of(organization_id, app)

        return any(_same_pipeline(spec, job, kind) for spec in specs)

    def refusal(self, organization_id: str, app: App, ref: str) -> str | None:
        """Why a caller without app.release may not start the app's job on `ref`, or None when they may."""
        if self.deploys(organization_id, app):
            return (
                f"the CI job of {app.name} also deploys (a deploy target runs it): "
                "starting it needs app.release"
            )

        rules = gitflow_rules()

        if ref not in rules.protected and (
            rules.kind_of(ref) in rules.develop_based
            or PullRequestStore(self.db).is_open_head(app.id, ref)
        ):
            return None

        return (
            f"starting CI on {ref} needs app.release: without it a run starts only "
            "on a work branch (feature/…, bugfix/…) or the head of an open pull request"
        )

    def sync(self, organization_id: str, app: App) -> int:
        if self.context is None:
            raise ProviderError("CI sync needs the app's workspace")

        return self.sync_runs(
            organization_id, app, self.context.repo_of(app), self.targets_of(app)
        )

    def targets_of(self, app: App) -> list[TargetSpec]:
        if self.context is None:
            return []

        try:
            return list(self.context.config_of(app).targets)
        except ActionPlatformError:
            return []

    def start(
        self, organization_id: str, app: App, ref: str, releases: bool = False
    ) -> dict:
        """Start a run of the app's job on `ref` and import the runs right after, so the new one shows; a caller who cannot release (`releases` false) is held to `refusal`."""
        if self.context is None:
            raise ProviderError("CI start needs the app's workspace")

        if not releases and (why := self.refusal(organization_id, app, ref)):
            raise Forbidden(why)

        repo = self.context.repo_of(app)
        runner = self.runner_for(organization_id, app, repo)

        try:
            started = runner.start(app.ci_job, ref)
        except NotImplementedError as e:
            raise ProviderError(str(e)) from e

        with contextlib.suppress(ProviderError):
            self.sync_runs(organization_id, app, repo, self.targets_of(app))

        return {"id": started.id, "url": started.url, "ref": ref}

    def page(
        self,
        organization_id: str,
        app: App,
        page: int,
        per: int,
        error: str | None = None,
        refs: list[str] | None = None,
        shas: list[str] | None = None,
        source: str | None = None,
    ) -> CiRuns:
        found = CiRunStore(self.db).page(app.id, page, per, refs, shas, source)

        return CiRuns(
            link=self.link(organization_id, app),
            runs=[
                CiRunRow.model_validate(r, from_attributes=True) for r in found.items
            ],
            error=error,
            total=found.total,
            page=found.page,
            per=found.per,
        )

    def kind_of(self, organization_id: str, app: App) -> str:
        """The runner kind of `app`: its CI host's, else the one embedded in its source host."""
        if app.ci_host_id:
            host = self.directory.ci_host(organization_id, app.ci_host_id)

            return host.kind if host else "none"

        host_id = self.directory.app_host_id(organization_id, app)
        source = self.directory.host(organization_id, host_id) if host_id else None

        return embedded_ci_kind(source.kind if source else None)

    def kinds(self, organization_id: str, apps: list[App]) -> dict[str, str]:
        """The runner kind of each app by app id, from the organization's hosts read once; an app whose host the url alone resolves is asked one by one."""
        ci_hosts = {h.id: h for h in self.directory.ci_hosts_of(organization_id)}
        sources = {h.id: h for h in self.directory.hosts_of(organization_id)}
        found: dict[str, str] = {}

        for app in apps:
            if app.ci_host_id:
                host = ci_hosts.get(app.ci_host_id)
                found[app.id] = host.kind if host else "none"
            elif app.source_host_id in sources:
                found[app.id] = embedded_ci_kind(sources[app.source_host_id].kind)
            else:
                found[app.id] = self.kind_of(organization_id, app)

        return found

    def host_runner(
        self, organization_id: str, ci_host_id: str, repo: str | None = None
    ) -> CIRunner:
        """The runner of one CI server of the organization, with the platform's own credential for it."""
        creds = self.directory.ci_credentials_for(organization_id, ci_host_id)

        if creds is None:
            raise ProviderError("the app's CI host is gone; connect it again")

        return build_ci_runner(
            creds.kind,
            base_url=creds.base_url,
            token=creds.token,
            username=creds.username,
            repo=repo,
        )

    def runner_for(self, organization_id: str, app: App, repo: str) -> CIRunner:
        if app.ci_host_id:
            return self.host_runner(organization_id, app.ci_host_id, repo)

        creds = self.directory.for_app(organization_id, app)
        kind = embedded_ci_kind(creds.kind if creds else None)

        return build_ci_runner(
            kind,
            base_url=creds.base_url if creds else None,
            token=creds.token if creds else None,
            repo=repo,
        )

    def feeds(
        self,
        organization_id: str,
        app: App,
        repo: str,
        targets: Sequence[TargetSpec] = (),
    ) -> list[tuple[CIRunner, str]]:
        """Each runner and job whose runs the app's CI page lists: the linked job, else the jobs its deploy targets run on that CI server, plus the code host's own CI next to a CI server."""
        runner = self.runner_for(organization_id, app, repo)

        if app.ci_job or runner.name in EMBEDDED_EXECUTORS:
            found = [(runner, app.ci_job or "")]
        else:
            found = [(runner, job) for job in server_jobs(targets, runner.name)]

        if not app.ci_host_id:
            return found

        creds = self.directory.for_app(organization_id, app)
        kind = embedded_ci_kind(creds.kind if creds else None)

        if creds is None or kind == "none":
            return found

        code_host = build_ci_runner(
            kind, base_url=creds.base_url, token=creds.token, repo=repo
        )

        return [*found, (code_host, "")]

    def sync_runs(
        self,
        organization_id: str,
        app: App,
        repo: str,
        targets: Sequence[TargetSpec] = (),
    ) -> int:
        return sync_runs(
            within(self.db), self.sealer, organization_id, app, repo, targets
        )


def server_jobs(targets: Sequence[TargetSpec], kind: str) -> list[str]:
    """The jobs the deploy targets run on a CI server of `kind`, each once."""
    return list(
        dict.fromkeys(spec.job for spec in targets if spec.run_by == kind and spec.job)
    )


def sync_runs(
    sessions: Sessions,
    sealer: Sealer | None,
    organization_id: str,
    app: App,
    repo: str,
    targets: Sequence[TargetSpec] = (),
) -> int:
    """The latest runs of every job the app's CI page lists into `ci_run`; no session is open while a CI answers. A CI that fails is raised once the others are stored."""
    with sessions() as db:
        feeds = CiService(db, sealer).feeds(organization_id, app, repo, targets)

    read: list[tuple[str, str, list[Run]]] = []
    failure: ActionPlatformError | None = None

    for runner, job in feeds:
        try:
            read.append((runner.name, job, runner.runs(job, LIMIT)))
        except ActionPlatformError as e:
            failure = failure or e

    with sessions() as db:
        store = CiRunStore(db)
        count = sum(
            store.upsert(app.id, source, runs, job) for source, job, runs in read
        )

    if failure is not None:
        raise failure

    return count


def _job_name(value: str | None) -> str:
    return (value or "").strip().removeprefix(WORKFLOWS)


def _same_pipeline(spec: TargetSpec, job: str, kind: str) -> bool:
    if spec.platform or spec.run_by == "manual":
        return False

    if job and job in (_job_name(spec.job), _job_name(spec.workflow)):
        return True

    return spec.run_by == kind and (kind in WHOLE_PIPELINE or not job)
