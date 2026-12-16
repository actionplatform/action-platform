from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import tomllib

from action_platform.abc.deploy_target import DeployTarget
from action_platform.core.exception import TemplateError
from action_platform.core.files import CONFIG_FILE
from action_platform.core.scaffold.installer import install
from action_platform.core.scaffold.platform_services import (
    enable_platform_service,
    is_platform_service,
)
from action_platform.core.wiring import wired
from app.core.errors import Invalid
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.workspace.registry import Registry
from app.schemas import SourceSpec
from app.services.templates import TemplateRepos
from app.services.workspace import Workspaces
from app.services.workspace.facts import AppFacts
from app.services.workspace.links import check_links

ConfigGuard = Callable[[dict, dict], None]


class ConfigurationService:
    def __init__(self, registry: Registry, configs: ConfigStore | None = None) -> None:
        self.registry = registry
        self.configs = configs or ConfigStore(registry.store.database)

    @contextmanager
    def _editing(self, id: str) -> Iterator[Path]:
        """The app's checkout for one edit; whatever the block changes becomes the app's pending edits."""
        with Workspaces(self.registry).scratch(id) as (_, root):
            yield root
            self.registry.drafts.capture(id, root)

    def manifest(self, id: str) -> dict:
        """The configuration the platform keeps, rendered as platform.toml; whether the clone's file matches it."""
        return AppFacts(self.registry, self.configs).manifest(id)

    def write_manifest(self, id: str, content: str) -> dict:
        """Save to the platform — nothing in the repository changes until the mirror is exported."""
        try:
            data = tomllib.loads(content)
        except tomllib.TOMLDecodeError as e:
            raise Invalid(f"invalid TOML: {e}") from e

        check_links(data)
        self.configs.set(id, data)

        return self.manifest(id)

    def export_manifest(self, id: str) -> dict:
        """Write platform.toml in the clone from what the platform keeps — a pending change to commit like any other."""
        with self._editing(id) as root:
            self.configs.export(id, root)

        return self.manifest(id)

    def set_cloud(
        self, id: str, target: str, source: SourceSpec | str | None = None
    ) -> dict:
        repo, matrix = TemplateRepos.resolve(source)

        with self._editing(id) as root:
            try:
                wired.scaffolder().apply_cloud(repo, matrix.cloud(target), root)
            except TemplateError as e:
                raise Invalid(str(e)) from e

            self._remember(id, root)

        return {"target": target}

    def apply_overlay(
        self, id: str, kind: str, source: SourceSpec | str | None = None
    ) -> None:
        """A target's overlay files as pending changes; the deploy table is the platform's record and stays as it is."""
        repo, matrix = TemplateRepos.resolve(source)
        with self._editing(id) as root:
            try:
                wired.scaffolder().apply_cloud(
                    repo, matrix.cloud(kind), root, record=False
                )
            except TemplateError as e:
                raise Invalid(str(e)) from e

            self._remember(id, root, deploy=False)

    def set_runtime(
        self, id: str, runtime: str, targets: list[type[DeployTarget]]
    ) -> None:
        """`[project] runtime` set in what the platform keeps, then platform.toml exported and every target's own files pinned to it, as pending changes."""
        data = dict(self.configs.get(id) or {})
        data["project"] = {**(data.get("project") or {}), "runtime": runtime}
        self.configs.set(id, data)

        with self._editing(id) as root:
            self.configs.export(id, root)

            for target in targets:
                target.pin_runtime(root, runtime)

    def _remember(
        self,
        id: str,
        root: Path,
        deploy: bool = True,
        guard: ConfigGuard | None = None,
    ) -> None:
        """An overlay wrote `[deploy]` or `[services]` into the clone's file; the platform's record takes them once `guard` accepts the change."""
        file = root / CONFIG_FILE

        if not file.exists():
            return

        data = tomllib.loads(file.read_text(encoding="utf-8"))
        tables = {"services": data.get("services", {})}

        if deploy:
            tables["deploy"] = data.get("deploy", {})

        if guard is not None:
            before = self.configs.get(id) or {}
            guard(before, {**before, **tables})

        self.configs.merge(id, root, **tables)

    def add_service(
        self,
        id: str,
        name: str,
        provider: str | None,
        source: SourceSpec | str | None = None,
        guard: ConfigGuard | None = None,
    ) -> dict:
        """A service's template applied to the clone, or for a service the platform runs (secrets) its `<name> = "platform"` line; `guard` checks the configuration it leaves against the stored one before anything is kept."""
        if is_platform_service(name):
            with self._editing(id) as root:
                chosen = enable_platform_service(root, name, provider)
                self._remember(id, root, deploy=False, guard=guard)

            return {"name": name, "provider": chosen}

        repo, matrix = TemplateRepos.resolve(source)
        service = next((s for s in matrix.services if s.name == name), None)

        if service is None:
            raise Invalid(f"unknown service: {name}")

        with self._editing(id) as root:
            file = root / CONFIG_FILE
            deploy = _deploy_of(_read(file))
            wired.scaffolder().apply_service(repo, service, root, provider=provider)
            self._remember(
                id, root, deploy=_deploy_of(_read(file)) != deploy, guard=guard
            )

        return {
            "name": name,
            "provider": provider or (service.providers[0] if service.providers else ""),
        }

    def changes(self, id: str) -> dict:
        files = self.registry.drafts.paths(id)

        return {"files": files, "clean": not files}

    def discard(self, id: str) -> dict:
        self.registry.drafts.clear(id)

        return {"clean": True, "files": []}

    def install_platform(
        self,
        id: str,
        type_: str,
        language: str | None,
        ci: str | None,
        guard: ConfigGuard | None = None,
    ) -> dict:
        """The platform's files added to the clone where missing; a platform.toml it rewrites is checked by `guard` against the stored configuration before it becomes a pending change."""
        entry = self.registry.get(id)

        with self._editing(id) as root:
            file = root / CONFIG_FILE
            text = _read(file)
            plan = install(root, type_=type_, language=language, ci=ci, name=entry.name)
            written = _read(file)

            if guard is not None and written is not None and written != text:
                guard(self.configs.get(id) or {}, tomllib.loads(written))

        return {"installed": plan.created, "report": plan.report()}


def _read(file: Path) -> str | None:
    return file.read_text(encoding="utf-8") if file.exists() else None


def _deploy_of(text: str | None) -> dict:
    return tomllib.loads(text).get("deploy") or {} if text else {}
