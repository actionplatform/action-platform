"""App › Settings › Runtime: `[project] runtime` against what the repository declares and the runtimes each deploy target runs, and a change of it as pending edits of platform.toml and of the targets' own files."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from typing import Any

from action_platform.abc.deploy_target import DeployTarget
from action_platform.core.exception import ActionPlatformError, ConfigError
from action_platform.core.language_runtime import (
    Files,
    RuntimeStatus,
    RuntimeVersion,
    runtime_status,
)
from action_platform.core.targets import TargetSpec, parse_targets
from action_platform.providers.deploy import BUILTIN_DEPLOY_TARGETS
from app.core.db.models import App
from app.core.errors import Invalid, ServiceError
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.workspace.registry import Registry
from app.schemas import SourceCredentials
from app.services.configuration.service import ConfigurationService
from app.services.deploy_targets.providers import provided
from app.services.workspace.views import ReleaseFiles

WORST = ("unset", "ok", "deprecating", "mismatch", "unsupported")
Target = tuple[TargetSpec, type[DeployTarget] | None]


class NoFiles:
    def read_text(self, path: str) -> str | None:
        return None


def options_of(lists: list[list[RuntimeVersion]]) -> list[RuntimeVersion] | None:
    """The runtimes every target that lists some runs, in the first one's order; None when none lists any."""
    if not lists:
        return None

    first, *rest = lists

    return [r for r in first if all(any(o.id == r.id for o in row) for row in rest)]


def supported_of(
    provider: type[DeployTarget] | None, language: str
) -> list[RuntimeVersion] | None:
    """The runtimes a target kind runs for `language`; None for any, and for a kind no provider deploys."""
    return provider.runtimes(language) if provider is not None else None


def check_view(check: Any) -> dict[str, Any]:
    return {
        "id": check.id,
        "ok": check.ok,
        "detail": check.detail,
        "level": check.level,
        "severity": check.severity,
        "fix": check.fix,
        "target": check.target,
    }


def target_view(spec: TargetSpec, found: RuntimeStatus) -> dict[str, Any]:
    return {
        "name": spec.name,
        "kind": spec.kind,
        "supported": (
            None if found.supported is None else [r.as_dict() for r in found.supported]
        ),
        "status": found.status,
        "checks": [check_view(c) for c in found.checks],
    }


class RuntimeService:
    def __init__(
        self,
        registry: Registry,
        configs: ConfigStore,
        credentials: Callable[[str], SourceCredentials | None],
    ) -> None:
        self.registry = registry
        self.configs = configs
        self.credentials = credentials

    def read(self, app: App) -> dict[str, Any]:
        """The language, the setting, the version the head of the app's branch declares, each target's runtimes and checks, the runtimes a change may pick (None: any) and the worst status."""
        config = self.configs.config_of(app.registry_id)
        language = config.language
        runtime = config.runtime or None

        targets = self._targets(app)

        with self._files(app) as files:
            alone = runtime_status(language, runtime, files, None, "")
            rows = [
                (spec, self._status(spec, provider, language, runtime, files))
                for spec, provider in targets
            ]

        statuses = [found.status for _, found in rows] or [alone.status]
        options = self._options(targets, language)

        return {
            "language": language,
            "configured": runtime,
            "declared": alone.declared,
            "status": max(statuses, key=WORST.index),
            "options": None if options is None else [r.as_dict() for r in options],
            "targets": [target_view(spec, found) for spec, found in rows],
        }

    def change(self, app: App, runtime: str) -> None:
        """`[project] runtime` set to `runtime` once every target runs it, platform.toml and the targets' files pinned to it as pending changes."""
        language = self.configs.config_of(app.registry_id).language
        targets = self._targets(app)
        options = self._options(targets, language)

        if options is not None and runtime not in {r.id for r in options}:
            ids = ", ".join(r.id for r in options) or "none"
            raise Invalid(
                f"{app.name}'s deploy targets do not run {runtime}; they run {ids}"
            )

        providers = [provider for _, provider in targets if provider is not None]

        ConfigurationService(self.registry, self.configs).set_runtime(
            app.registry_id, runtime, providers
        )

    @staticmethod
    def _options(targets: list[Target], language: str) -> list[RuntimeVersion] | None:
        listed = [supported_of(provider, language) for _, provider in targets]

        return options_of([rows for rows in listed if rows is not None])

    @staticmethod
    def _status(
        spec: TargetSpec,
        provider: type[DeployTarget] | None,
        language: str,
        runtime: str | None,
        files: Files,
    ) -> RuntimeStatus:
        return runtime_status(
            language, runtime, files, supported_of(provider, language), spec.name
        )

    def _targets(self, app: App) -> list[Target]:
        deploy = (self.configs.get(app.registry_id) or {}).get("deploy") or {}

        try:
            specs = parse_targets(deploy)
        except ConfigError as e:
            raise Invalid(f"the configuration's deploy targets are invalid: {e}") from e

        providers = {**BUILTIN_DEPLOY_TARGETS, **provided()}

        return [(spec, providers.get(spec.kind)) for spec in specs]

    @contextmanager
    def _files(self, app: App) -> Iterator[Files]:
        """The head of the app's branch; no files when the remote cannot be read, so the declared version is unknown rather than the page failing."""
        files = ReleaseFiles(self.registry, self.credentials(app.registry_id))

        with ExitStack() as stack:
            try:
                view: Files = stack.enter_context(files.at_head(app.registry_id))
            except (ServiceError, ActionPlatformError):
                view = NoFiles()

            yield view


__all__ = ["RuntimeService", "options_of"]
