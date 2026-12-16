"""Whether a release can reach a stage, answered before anyone deploys it.

Static checks look at the repository at the release tag: targets declared, tag well-formed, manifests at the tag's version, lockfiles beside their manifests. Target checks are what each DeployTarget can verify without building or changing anything — credentials, permissions, the destination's state. Neither builds; a green readiness says nothing about compiling."""

from __future__ import annotations

import re
from copy import copy
from pathlib import Path

from action_platform.abc.deploy_target import DeployTarget
from action_platform.core.assume_role import explain_in, explained_check
from action_platform.core.config import Config
from action_platform.core.context import Check, Context
from action_platform.core.deploy_rule import HINT, starting_triggers
from action_platform.core.exception import (
    ActionPlatformError,
    CIServerMissing,
    DeployError,
    ProviderMissing,
    TargetOptionMissing,
)
from action_platform.core.language_runtime import runtime_status
from action_platform.core.release.deploy import missing_target
from action_platform.core.release.versioning import VERSION_PATTERNS
from action_platform.core.repo_view import LocalView, RepoView
from action_platform.core.rollout.support import strategy_check
from action_platform.core.scopes import ScopeSpec, shape_check, shape_of
from action_platform.core.targets import VERSION, TargetSpec
from action_platform.core.wiring import slot, wired
from action_platform.runtime.logging import logger

LOCKFILES = {
    "pyproject.toml": ("uv.lock", "poetry.lock", "pdm.lock", "requirements.txt"),
    "package.json": ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb"),
    "Gemfile": ("Gemfile.lock",),
    "Cargo.toml": ("Cargo.lock",),
    "composer.json": ("composer.lock",),
    "go.mod": ("go.sum",),
}


@slot("readiness")
class Readiness:
    def __init__(
        self, config: Config, repo_root: Path, deployer, files: RepoView | None = None
    ) -> None:
        self.config = config
        self.root = Path(repo_root)
        self.deployer = deployer
        self.files = files or getattr(deployer, "files", None) or LocalView(self.root)

    def check(
        self,
        stage: str,
        version: str | None = None,
        target: str | None = None,
        shape: str | None = None,
        strategy: str | None = None,
    ) -> list[Check]:
        checks: list[Check] = []
        scope = self._scope(stage)
        checks.append(self._stage(stage, scope))

        try:
            tag, shipped = self.deployer.release_tag(version)
        except ActionPlatformError as e:
            checks.append(
                Check(
                    "release.tag",
                    False,
                    str(e),
                    level="static",
                    fix="release first, then check readiness of that release",
                )
            )

            return checks

        checks.append(self._tag(tag))

        if scope is not None:
            checks.append(shape_check(scope, shipped, shape or shape_of(shipped)))

        try:
            targets = self.deployer.runnable(target, stage)
            observed = self.deployer.observed(target, stage)

            if not targets and not observed:
                raise DeployError(missing_target(target, stage))
        except ActionPlatformError as e:
            checks.append(
                Check(
                    "deploy.targets",
                    False,
                    str(e),
                    level="static",
                    fix=(
                        e.fix
                        if isinstance(
                            e, CIServerMissing | ProviderMissing | TargetOptionMissing
                        )
                        else "declare a target under [deploy] in platform.toml"
                    ),
                )
            )

            return checks

        checks.append(
            Check(
                "deploy.targets",
                True,
                ", ".join(
                    [t.name for t in targets]
                    + [f"{t.name} (observed, {t.run_by})" for t in observed]
                ),
                level="static",
            )
        )

        checks.extend(
            self._unscoped([t.name for t in targets] + [t.name for t in observed])
        )

        if strategy:
            checks.append(self._strategy(targets, strategy))

        with self.deployer.at_release(tag):
            checks.extend(self._manifests(shipped))
            checks.extend(self._lockfiles())
            checks.extend(self._triggers([t.name for t in targets]))
            ctx = self.deployer._context(stage=stage)
            ctx.current_version = ctx.next_version = shipped
            ctx.tag = tag
            ctx.criticality = scope.criticality if scope else ""

            for t in targets:
                checks.extend(self._runtime(t))
                checks.extend(self._target(t, ctx))

            for spec in observed:
                seen = copy(ctx)
                seen.observed = True
                checks.extend(self._observed(spec, seen))

        return checks

    def _unscoped(self, names: list[str]) -> list[Check]:
        """A warning for each target that serves this stage only because it declares no `stages`."""
        try:
            specs = self.config.targets
        except ActionPlatformError:
            return []

        return [
            Check(
                "deploy.stages",
                False,
                f"{spec.name} declares no stages, so it serves every scope",
                level="static",
                severity="warning",
                fix=f"set stages = [...] on the [[deploy.targets]] {spec.name} in platform.toml",
                target=spec.name,
            )
            for spec in specs
            if spec.name in names and not spec.stages
        ]

    def _triggers(self, names: list[str]) -> list[Check]:
        """A warning for each dispatched GitHub Actions workflow that a release or a tag push also starts: a deploy begins only when the platform dispatches it."""
        try:
            specs = self.config.targets
        except ActionPlatformError:
            return []

        checks: list[Check] = []

        for spec in specs:
            if spec.name not in names or not spec.dispatched or not spec.workflow:
                continue

            if spec.run_by != "github_actions":
                continue

            text = self.files.read_text(f".github/workflows/{spec.workflow}")
            found = starting_triggers(text) if text else []

            if not found:
                continue

            checks.append(
                Check(
                    "deploy.workflow",
                    False,
                    f"{spec.workflow} also starts on {' and '.join(found)}, so a release starts a deploy the platform did not dispatch",
                    level="static",
                    severity="warning",
                    fix=f"{HINT} ({spec.workflow})",
                    target=spec.name,
                )
            )

        return checks

    def _strategy(self, targets: list[DeployTarget], strategy: str) -> Check:
        try:
            return strategy_check(targets, strategy)
        except ActionPlatformError as e:
            return Check("deploy.strategy", False, str(e), level="static")

    def _runtime(self, target: DeployTarget) -> list[Check]:
        """`[project] runtime` against the target's runtimes and what the repository declares at the release."""
        found = runtime_status(
            self.config.language,
            self.config.runtime,
            self.files,
            type(target).runtimes(self.config.language),
            target.name,
        )

        for check in found.checks:
            check.level = "static"

        return found.checks

    def _observed(self, spec: TargetSpec, ctx: Context) -> list[Check]:
        """An observed target's own checks, when its kind has a provider: they inform and never block, since the platform does not run it."""
        if not self.config.provides(spec.kind):
            return []

        try:
            target = self.config.target(spec.name)
        except ActionPlatformError as e:
            return [
                Check(
                    "target.readiness",
                    False,
                    str(e),
                    level="target",
                    severity="warning",
                    target=spec.name,
                )
            ]

        found = self._target(target, ctx)

        for check in found:
            check.severity = "warning"

        return found

    def _scope(self, stage: str) -> ScopeSpec | None:
        try:
            return next((s for s in self.config.scopes if s.name == stage), None)
        except ActionPlatformError:
            return None

    def _stage(self, stage: str, scope: ScopeSpec | None) -> Check:
        if scope is not None:
            return Check(
                "deploy.stage",
                True,
                f"{scope.name} · {scope.kind} · {scope.criticality}",
                level="static",
            )

        names = [s.name for s in self._scopes()]

        return Check(
            "deploy.stage",
            False,
            f"no scope {stage!r}"
            + (
                f" (scopes: {', '.join(names)})" if names else "; the app has no scopes"
            ),
            level="static",
            fix="create the scope first — no scope, no deploy",
        )

    def _scopes(self) -> list[ScopeSpec]:
        try:
            return self.config.scopes
        except ActionPlatformError:
            return []

    def _tag(self, tag: str) -> Check:
        ok = VERSION.match(tag) is not None

        return Check(
            "release.tag",
            ok,
            tag if ok else f"{tag!r} is not <component/>v<major.minor.patch>",
            level="static",
            fix=None if ok else "tag releases as v1.2.3 or <component>/v1.2.3",
        )

    def _manifests(self, version: str) -> list[Check]:
        checks: list[Check] = []

        for name, pattern in VERSION_PATTERNS.items():
            text = self.files.read_text(name)

            if text is None:
                continue

            found = pattern.search(text)
            declared = _between(found) if found else None

            if declared is None:
                continue

            ok = declared == version

            checks.append(
                Check(
                    f"manifest.{name}",
                    ok,
                    f"{name} declares {declared}"
                    + ("" if ok else f", the release is {version}"),
                    level="static",
                    fix=None
                    if ok
                    else f"set version = {version} in {name} and re-tag, or let the platform cut the release",
                )
            )

        return checks

    def _lockfiles(self) -> list[Check]:
        checks: list[Check] = []

        for manifest, locks in LOCKFILES.items():
            if not self.files.exists(manifest):
                continue

            present = [lock for lock in locks if self.files.exists(lock)]
            checks.append(
                Check(
                    f"lockfile.{manifest}",
                    bool(present),
                    present[0] if present else f"{manifest} has no lockfile beside it",
                    level="static",
                    severity="warning",
                    fix=None
                    if present
                    else f"commit one of {', '.join(locks)} so the build resolves the same versions everywhere",
                )
            )

        return checks

    def _target(self, target: DeployTarget, ctx: Context) -> list[Check]:
        try:
            found = target.readiness(ctx)
        except ActionPlatformError as e:
            return [
                Check(
                    "target.readiness",
                    False,
                    explain_in(ctx, str(e)),
                    level="target",
                    target=target.name,
                )
            ]
        except Exception as e:
            logger.warning("readiness of %s failed", target.name, exc_info=True)

            return [
                Check(
                    "target.readiness",
                    False,
                    f"{type(e).__name__}: {e}",
                    level="target",
                    target=target.name,
                )
            ]

        found = [explained_check(ctx, check) for check in found]

        for check in found:
            check.target = check.target or target.name
            check.level = check.level or "target"

        return found


def _between(found: re.Match) -> str:
    return found.group(0)[len(found.group(1)) : -len(found.group(2))]


def readiness(
    config: Config,
    repo_root: Path,
    stage: str,
    version: str | None = None,
    target: str | None = None,
    strategy: str | None = None,
) -> list[Check]:
    return wired.readiness(config, repo_root, wired.deployer(config, repo_root)).check(
        stage, version=version, target=target, strategy=strategy
    )
