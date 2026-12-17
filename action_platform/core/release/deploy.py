"""Deploy, rollback, diagnose, destroy against the [deploy] targets of one repository.

A deploy ships a release, never a working tree: it names a version (or takes the tag HEAD sits on), checks that tag out for the duration, and puts the repository back afterwards."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from functools import partial
from pathlib import Path

from action_platform.abc.deploy_target import DeployTarget
from action_platform.core.assume_role import explained_result, explaining
from action_platform.core.config import Config
from action_platform.core.context import Context, Deferred, DeployResult, Diagnosis
from action_platform.core.exception import DeployError, NotRunHere
from action_platform.core.flow.local.repository import Repository
from action_platform.core.observe import (
    NoObserveSource,
    Observation,
    ObserveQuery,
    metric_of,
    signal_of,
)
from action_platform.core.release.tags import split_tag
from action_platform.core.repo_view import RepoView
from action_platform.core.targets import TargetSpec
from action_platform.core.wiring import Wiring, slot, wired
from action_platform.runtime.logging import logger


@slot("deployer")
class Deployer:
    wiring: Wiring | None = None

    def __init__(
        self,
        config: Config,
        repo: Repository | Path,
        identity: Callable[[str], str] | None = None,
        env: dict[str, str] | None = None,
        files: RepoView | None = None,
    ) -> None:
        self.config = config
        self.repo = repo if isinstance(repo, Repository) else Repository(repo)
        self.identity = identity
        self.env = dict(env or {})
        self.files = files

    def runnable(
        self, name: str | None = None, stage: str | None = None
    ) -> list[DeployTarget]:
        """The targets a deploy runs: the platform's own and the dispatched ones, those serving `stage` when a target lists stages, `name` alone when given; only those are built."""
        return self.config.runnable(name, stage)

    def observed(
        self, name: str | None = None, stage: str | None = None
    ) -> list[TargetSpec]:
        """The targets someone else deploys and the platform only records, filtered like `runnable`."""
        return [
            t
            for t in self.config.targets
            if t.observed
            and (name is None or t.name == name)
            and (stage is None or t.serves(stage))
        ]

    def targets(
        self, name: str | None = None, stage: str | None = None
    ) -> list[DeployTarget]:
        """The targets a deploy runs; refused when there are none, naming who deploys the observed ones that matched."""
        targets = self.runnable(name, stage)

        if targets:
            return targets

        observed = self.observed(name, stage)

        if observed:
            raise NotRunHere(
                "; ".join(self._not_run(t) for t in observed)
                + "; once its pipeline ran, sync the deployments: `deployments list --sync`, or deployments_list(sync=true)"
            )

        raise DeployError(missing_target(name, stage))

    def shipping(
        self, name: str | None, stage: str | None, component: str
    ) -> list[DeployTarget]:
        """The targets of `targets` that ship releases of `component`: a target declaring a component takes only its tags, one without takes only root tags."""
        specs = {s.name: s for s in self.config.targets}
        found = [
            t
            for t in self.targets(name, stage)
            if t.name not in specs or specs[t.name].component == component
        ]

        if found:
            return found

        raise DeployError(
            f"no deploy target ships {component or 'root'} releases"
            f" (filter={name!r}, stage={stage!r}): set `component` on its [[deploy.targets]]"
        )

    def _not_run(self, spec: TargetSpec) -> str:
        """Why `spec` is not deployed here and, when a target the platform runs starts the same pipeline, which scope to deploy instead."""
        found = f"{spec.name} is deployed by {spec.run_by}; the platform records it, it does not run it"
        pipeline = spec.job or spec.workflow
        publishers = [
            t
            for t in self.config.targets
            if pipeline
            and not t.observed
            and t.run_by == spec.run_by
            and (t.job or t.workflow) == pipeline
        ]

        if not publishers:
            return found

        scopes = ", ".join(
            f"{t.name} on {', '.join(t.stages) or 'every scope'}" for t in publishers
        )

        return f"{found}: {pipeline} publishes it, run by the platform as {scopes} — deploy that scope instead"

    def _context(self, dry_run: bool = False, stage: str | None = None) -> Context:
        if self.files is not None:
            ctx = Context(
                repo_root=Deferred(self.files.materialize),
                dry_run=dry_run,
                stage=stage or "",
                files=self.files,
            )
        else:
            ctx = (
                (self.wiring or wired)
                .releaser(self.config, self.repo)
                .context(dry_run=dry_run, stage=stage)
            )

        ctx.next_version = ctx.current_version
        ctx.identity = self.identity
        ctx.env = {**ctx.env, **self.env}

        return ctx

    def release_tag(self, version: str | None = None) -> tuple[str, str]:
        """The tag a deploy ships and its version: `v<version>` (or the tag itself when `version` names one), else the tag HEAD sits on — or the ref `files` is pinned at. Anything else is refused — a deploy is always a release."""
        if self.files is not None:
            pinned = self.files.ref

            if version and pinned not in (version, f"v{version.lstrip('v')}"):
                raise DeployError(
                    f"no release {version!r}: the files read are {pinned}"
                )

            return pinned, split_tag(pinned)[1]

        if version:
            candidates = [version, f"v{version.lstrip('v')}"]
            tag = next((c for c in candidates if self.repo.has_tag(c)), None)

            if tag is None:
                raise DeployError(
                    f"no release {version!r}: tags are {', '.join(self.repo.tags()[-5:]) or 'none'} — release first"
                )
        else:
            tag = self.repo.tag_at_head()

            if tag is None:
                raise DeployError(
                    "a deploy ships a release: pass the version to deploy, or check out a release tag"
                )

        return tag, split_tag(tag)[1]

    @contextmanager
    def at_release(self, tag: str) -> Iterator[None]:
        """The repository checked out at `tag` for the block, then back where it was; nothing to do when `files` already reads the tag."""
        if self.files is not None:
            yield
            return

        before = self.repo.branch
        moved = self.repo.tag_at_head() != tag

        if moved:
            self.repo.checkout(tag)

        try:
            yield
        finally:
            if moved and before and before != "HEAD":
                self.repo.checkout(before)

    def deploy(
        self,
        target: str | None = None,
        dry_run: bool = False,
        stage: str | None = None,
        version: str | None = None,
        skip_gates: tuple[str, ...] = (),
        workload_env: dict[str, str] | None = None,
    ) -> list[DeployResult]:
        """Ship the release to the targets serving `stage`; `workload_env` reaches each target through `environment` before its deploy and is never kept on the context."""
        ctx = self._context(dry_run=dry_run, stage=stage)
        ctx.criticality = self.config.scope(ctx.stage).criticality
        ctx.skip_gates = tuple(skip_gates)
        tag, shipped = self.release_tag(version)
        ctx.current_version = ctx.next_version = shipped
        ctx.tag = tag
        results: list[DeployResult] = []
        covered: set[str] = set()

        with self.at_release(tag):
            for t in self.shipping(target, ctx.stage, split_tag(tag)[0]):
                if t.name in covered:
                    continue

                logger.info(
                    "deploy target=%s stage=%s version=%s tag=%s",
                    t.name,
                    ctx.stage,
                    shipped,
                    tag,
                )
                undeclared = [
                    g for g in ctx.skip_gates if g not in getattr(t, "gates", ())
                ]

                if undeclared:
                    raise DeployError(
                        f"{t.name} has no gate {', '.join(undeclared)}: declare it in gates of [[deploy.targets]], or deploy another --target"
                    )

                explaining(ctx, partial(t.preflight, ctx))

                if dry_run:
                    results.append(
                        DeployResult(ok=True, target=t.name, version=shipped)
                    )
                    continue

                if workload_env:
                    t.environment(ctx, dict(workload_env))

                result = explained_result(ctx, explaining(ctx, partial(t.deploy, ctx)))
                results.append(result)
                results.extend(
                    replace(result, stage=scope)
                    for scope in t.covers(ctx)
                    if scope != ctx.stage
                )

                for spec in self.config.runs_with(t.name):
                    covered.add(spec.name)
                    results.extend(shared(result, spec, ctx.stage))

        return results

    def lock_keys(
        self, target: str | None = None, stage: str | None = None
    ) -> list[str]:
        """The keys the targets of a deploy to `stage` name for what they change, each read from the context its deploy gets."""
        ctx = self._context(stage=stage)

        return [
            key for t in self.targets(target, ctx.stage) if (key := t.lock_key(ctx))
        ]

    def rollback(
        self,
        target: str | None = None,
        to_version: str | None = None,
        stage: str | None = None,
    ) -> None:
        ctx = self._context(stage=stage)

        for t in self.targets(target, ctx.stage):
            logger.info(
                "rollback target=%s stage=%s to=%s", t.name, ctx.stage, to_version
            )
            t.preflight(ctx)
            t.rollback(ctx, to_version)

    def diagnose(
        self, target: str | None = None, stage: str | None = None
    ) -> list[Diagnosis]:
        ctx = self._context(stage=stage)

        return [t.diagnose(ctx) for t in self.targets(target, ctx.stage)]

    def observe(
        self,
        signal: str,
        query: ObserveQuery,
        target: str | None = None,
        stage: str | None = None,
    ) -> list[Observation]:
        """`signal` of every target serving `stage` that resolves a driver reading it; refused with NoObserveSource when none does."""
        signal = signal_of(signal)

        if signal == "metrics":
            metric_of(query.metric)

        ctx = self._context(stage=stage)
        found: list[Observation] = []

        for t in self.runnable(target, ctx.stage or None):
            driver = t.observer(ctx)

            if driver is None or signal not in driver.signals:
                continue

            items = getattr(driver, signal)(query)
            found.append(Observation(t.name, ctx.stage, signal, list(items)))

        if not found:
            raise NoObserveSource()

        return found

    def destroy(self, target: str | None = None, stage: str | None = None) -> None:
        ctx = self._context(stage=stage)

        for t in self.targets(target, ctx.stage):
            logger.info("delete target=%s stage=%s", t.name, ctx.stage)
            t.preflight(ctx)
            t.delete(ctx)


def shared(
    result: DeployResult, spec: TargetSpec, stage: str | None
) -> list[DeployResult]:
    """What one run did for another target it deploys too: the same outcome, on the stage being deployed when that target serves it, else on each of its own."""
    stages = (
        [stage]
        if not spec.stages or (stage and stage in spec.stages)
        else list(spec.stages)
    )

    return [replace(result, target=spec.name, stage=s) for s in stages]


def missing_target(name: str | None, stage: str | None) -> str:
    return (
        f"no deploy target configured (filter={name!r}, stage={stage!r}) — "
        "run `action-platform cloud set <cloud>`"
    )


def deploy(
    config: Config,
    target_name: str | None,
    repo_root: Path,
    dry_run: bool = False,
    stage: str | None = None,
    version: str | None = None,
) -> list[DeployResult]:
    return wired.deployer(config, repo_root).deploy(
        target_name, dry_run=dry_run, stage=stage, version=version
    )


def rollback(
    config: Config,
    target_name: str | None,
    repo_root: Path,
    to_version: str | None = None,
    stage: str | None = None,
) -> None:
    wired.deployer(config, repo_root).rollback(
        target_name, to_version=to_version, stage=stage
    )


def diagnose(
    config: Config, target_name: str | None, repo_root: Path, stage: str | None = None
) -> list[Diagnosis]:
    return wired.deployer(config, repo_root).diagnose(target_name, stage=stage)


def destroy(
    config: Config, target_name: str | None, repo_root: Path, stage: str | None = None
) -> None:
    wired.deployer(config, repo_root).destroy(target_name, stage=stage)
