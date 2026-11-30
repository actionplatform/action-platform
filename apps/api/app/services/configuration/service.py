from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import tomllib

from action_platform.abc.deploy_target import DeployTarget
from action_platform.core.exception import TemplateError
from action_platform.core.files import CONFIG_FILE
from action_platform.core.scaffold.installer import install
from action_platform.core.wiring import wired
from app.core.errors import Invalid
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.workspace.registry import Registry
from app.schemas import SourceSpec
from app.services.templates import TemplateRepos
from app.services.workspace import Workspaces
from app.services.workspace.facts import AppFacts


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

    def _remember(self, id: str, root: Path, deploy: bool = True) -> None:
        """An overlay wrote `[deploy]` or `[services]` into the clone's file; the platform's record takes them."""
        file = root / CONFIG_FILE

        if not file.exists():
            return

        data = tomllib.loads(file.read_text(encoding="utf-8"))
        tables = {"services": data.get("services", {})}

        if deploy:
            tables["deploy"] = data.get("deploy", {})

        self.configs.merge(id, root, **tables)

    def add_service(
        self,
        id: str,
        name: str,
        provider: str | None,
        source: SourceSpec | str | None = None,
    ) -> dict:
        repo, matrix = TemplateRepos.resolve(source)
        service = next((s for s in matrix.services if s.name == name), None)

        if service is None:
            raise Invalid(f"unknown service: {name}")

        with self._editing(id) as root:
            wired.scaffolder().apply_service(repo, service, root, provider=provider)
            self._remember(id, root)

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
        self, id: str, type_: str, language: str | None, ci: str | None
    ) -> dict:
        entry = self.registry.get(id)

        with self._editing(id) as root:
            plan = install(root, type_=type_, language=language, ci=ci, name=entry.name)

        return {"installed": plan.created, "report": plan.report()}
