"""What a checkout of an app says about it, read in one place: the detail the app page shows and the manifest the platform renders next to the file. Both the snapshot and the app service ask here, so neither needs the other."""

from __future__ import annotations

from pathlib import Path

import tomllib

from action_platform.core.files import CONFIG_FILE
from action_platform.core.flow.local.repository import Repository
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.workspace.registry import Registry
from app.services.workspace.checkout import Workspaces
from app.services.workspace.manifest import AppManifest


def same_toml(a: str, b: str) -> bool:
    try:
        return tomllib.loads(a) == tomllib.loads(b)
    except tomllib.TOMLDecodeError:
        return False


class AppFacts:
    def __init__(self, registry: Registry, configs: ConfigStore | None = None) -> None:
        self.registry = registry
        self.configs = configs or ConfigStore(registry.store.database)

    def detail(self, id: str, root: Path) -> dict:
        entry = self.registry.get(id)
        info = AppManifest(root, self.configs.resolve(id, root) or None).as_dict()
        info["id"] = id
        info["url"] = entry.url
        info["default_branch"] = entry.default_branch

        repo = Repository(root)
        info["branch"] = repo.branch if repo.exists() else entry.checked_out
        info["latest_tag"] = repo.latest_tag() if repo.exists() else None
        info["clean"] = not self.registry.drafts.paths(id)

        return info

    def manifest(self, id: str, root: Path | None = None) -> dict:
        """The configuration rendered as platform.toml and whether the branch's file matches it; without `root`, on a checkout made for the call."""
        if root is None:
            with Workspaces(self.registry).scratch(id) as (_, checkout):
                return self.manifest(id, checkout)

        content = self.configs.render(id, root)
        file = root / CONFIG_FILE
        mirrored = file.exists() and same_toml(
            file.read_text(encoding="utf-8"), content
        )

        return {"content": content, "mirrored": mirrored}
