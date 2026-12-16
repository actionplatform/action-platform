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


def omitted(file: str | None, data: dict) -> list[str]:
    """The top-level tables of the repository's platform.toml that `data` leaves out or holds differently."""
    if file is None:
        return []

    try:
        tables = tomllib.loads(file)
    except tomllib.TOMLDecodeError:
        return []

    return sorted(k for k, v in tables.items() if data.get(k) != v)


def manifest_view(content: str, file: str | None) -> dict:
    """The rendered configuration next to the repository's file as it is, naming what the rendering leaves out."""
    return {
        "content": content,
        "mirrored": file is not None and same_toml(file, content),
        "file": file,
        "omitted": omitted(file, tomllib.loads(content)),
    }


class AppFacts:
    def __init__(self, registry: Registry, configs: ConfigStore | None = None) -> None:
        self.registry = registry
        self.configs = configs or ConfigStore(registry.store.database)

    def detail(self, id: str, root: Path) -> dict:
        entry = self.registry.get(id)
        data = self.configs.resolve(id, root)
        info = AppManifest(root, data or None).as_dict()
        info["id"] = id
        info["url"] = entry.url
        info["default_branch"] = entry.default_branch

        repo = Repository(root)
        info["branch"] = repo.branch if repo.exists() else entry.checked_out
        info["latest_tag"] = repo.latest_tag() if repo.exists() else None
        info["clean"] = not self.registry.drafts.paths(id)
        info["omitted"] = omitted(_read(root / CONFIG_FILE), data)

        return info

    def manifest(self, id: str, root: Path | None = None) -> dict:
        """The configuration rendered as platform.toml and whether the branch's file matches it; without `root`, on a checkout made for the call."""
        if root is None:
            with Workspaces(self.registry).scratch(id) as (_, checkout):
                return self.manifest(id, checkout)

        return manifest_view(self.configs.render(id, root), _read(root / CONFIG_FILE))


def _read(file: Path) -> str | None:
    return file.read_text(encoding="utf-8") if file.exists() else None
