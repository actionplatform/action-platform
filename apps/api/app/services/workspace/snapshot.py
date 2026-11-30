"""What the app pages show, read from a row instead of a clone: taken from a checkout made for it, after every change the platform makes and on first sight, when the host cannot answer."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from action_platform.core.exception import ActionPlatformError
from app.core.errors import NotFound
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.workspace.registry import Registry
from app.repositories.workspace.snapshots import SnapshotStore
from app.services.workspace import git_auth as auth
from app.services.workspace.checkout import Workspaces
from app.services.workspace.facts import AppFacts
from app.services.workspace.remote_snapshot import COMMITS, from_host
from app.services.workspace.state import GitStateService


class SnapshotService:
    def __init__(self, registry: Registry, configs: ConfigStore | None = None) -> None:
        self.registry = registry
        self.configs = configs or ConfigStore(registry.store.database)
        self.store = SnapshotStore(registry.store.database)
        self.state = GitStateService(registry)

    def take(self, id: str, root: Path | None = None) -> dict:
        """Read everything from `root`, or from one checkout made for it, and keep it."""
        if root is None:
            with Workspaces(self.registry).scratch(id) as (_, checkout):
                return self.take(id, checkout)

        facts = AppFacts(self.registry, self.configs)
        data = {
            "detail": facts.detail(id, root),
            "gitflow": self.state.gitflow(root),
            "commits": self.state.commits(root, COMMITS),
            "branches": self.state.branches(root),
            "tags": self.state.tags(root),
            "releases": self.state.releases(root),
            "manifest": facts.manifest(id, root),
        }

        self.store.set(id, data)

        return data

    def forget(self, id: str) -> None:
        self.store.delete(id)

    def read(self, id: str) -> tuple[dict, datetime | None]:
        """The snapshot; an app without one gets it from its host with the credentials of the call, from the clone when the host cannot read it."""
        found = self.store.get(id)

        if found is None:
            built = from_host(self.registry, self.configs, id, auth.current())

            if built is not None:
                return built, None

            try:
                return self.take(id), None
            except ActionPlatformError:
                raise
            except FileNotFoundError as e:
                raise NotFound(str(e)) from e

        return found

    def detail(self, id: str) -> dict:
        data, taken = self.read(id)

        return self._detail(id, data, taken)

    def gitflow(self, id: str) -> dict:
        return self.read(id)[0]["gitflow"]

    def commits(self, id: str, limit: int) -> list[dict]:
        return self.read(id)[0]["commits"][:limit]

    def branches(self, id: str) -> list[dict]:
        return self.read(id)[0]["branches"]

    def tags(self, id: str) -> list[str]:
        return self.read(id)[0]["tags"]

    def releases(self, id: str) -> list[dict]:
        return self.read(id)[0]["releases"]

    def manifest(self, id: str) -> dict:
        return self.read(id)[0]["manifest"]

    def view(self, id: str, limit: int) -> dict:
        """Every piece of the snapshot an app screen shows, from one read, under the app's credentials."""
        with auth.for_entry(id):
            data, taken = self.read(id)

        return {
            "detail": self._detail(id, data, taken),
            "gitflow": data["gitflow"],
            "commits": data["commits"][:limit],
            "branches": data["branches"],
            "tags": data["tags"],
            "releases": data["releases"],
            "manifest": data["manifest"],
        }

    def _detail(self, id: str, data: dict, taken: datetime | None) -> dict:
        out: dict[str, Any] = dict(data["detail"])
        out["clean"] = not self.registry.drafts.paths(id)
        out["snapshot_at"] = taken

        return out
