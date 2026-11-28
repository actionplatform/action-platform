"""Registering, listing, inspecting, refreshing and removing apps."""

from __future__ import annotations

import logging
from contextlib import AbstractContextManager, nullcontext
from dataclasses import asdict
from pathlib import Path
from typing import Optional


from action_platform.abc.source_host import ReadsRepository
from action_platform.core import rest
from action_platform.core.exception import ConfigError, ProviderError
from action_platform.core.flow.remote import remote_refs
from action_platform.core.scaffold.installer import InstallError, install
from action_platform.providers.source import build_source_host
from app.core.shared.urls import GitUrl
from action_platform.core.files import CONFIG_FILE
from app.services.workspace import git_auth as auth
from app.repositories.workspace.registry import Entry, MissingManifest
from app.repositories.workspace.snapshots import SnapshotStore
from app.schemas import InstallSpec, SourceCredentials
from app.services.projects.apps.base import AppsBase
from app.services.workspace.checkout import Workspaces
from app.services.workspace.facts import AppFacts
from app.services.workspace.remote_snapshot import RemoteSnapshot
from app.services.workspace.snapshot import SnapshotService
from app.services.workspace.manifest import AppManifest
from app.core.errors import Invalid, NeedsInstall

log = logging.getLogger(__name__)


class AppInventory(AppsBase):
    def workspace(self, id: str) -> tuple[Entry, Path]:
        return Workspaces(self.registry).checkout(id)

    def list(self, only: set[str] | None = None) -> list[dict]:
        """Every app — or the ones in `only` — with what the platform knows about it: the snapshot taken after the last change, the clone when this instance has one and no snapshot exists yet. Listing clones nothing."""
        snapshots = SnapshotStore(self.registry.store.database)
        rows = []

        for entry in self.registry.list():
            if only is not None and entry.id not in only:
                continue

            row = asdict(entry)
            row["exists"] = bool(entry.url)
            row["branch"] = entry.checked_out
            row.update(self._summary(entry, snapshots.get(entry.id)))
            rows.append(row)

        return rows

    def _summary(self, entry: Entry, snapshot: Optional[tuple[dict, object]]) -> dict:
        if snapshot is not None:
            detail = snapshot[0].get("detail") or {}
            project = detail.get("project") or {}

            deploy = detail.get("deploy") or {}

            return {
                "language": project.get("language"),
                "type": project.get("type"),
                "last_version": detail.get("last_version"),
                "branch": detail.get("branch") or entry.checked_out,
                "deploy_target": deploy.get("target")
                if isinstance(deploy.get("target"), str)
                else None,
            }

        root = Path(entry.path)

        if not (root.is_dir() and (root / CONFIG_FILE).exists()):
            return {}

        info = AppManifest(root, self.configs.resolve(entry.id, root)).as_dict()

        deploy = info.get("deploy") or {}

        return {
            "language": info["project"].get("language"),
            "type": info["project"].get("type"),
            "last_version": info["last_version"],
            "deploy_target": deploy.get("target")
            if isinstance(deploy.get("target"), str)
            else None,
        }

    def add(
        self,
        url: str,
        name: Optional[str],
        credentials: Optional[SourceCredentials] = None,
        install_spec: Optional[InstallSpec] = None,
    ) -> dict:
        with auth.git_auth(credentials):
            try:
                entry = Workspaces(self.registry).adopt(
                    url, name, require_manifest=install_spec is None
                )
            except MissingManifest as e:
                raise NeedsInstall(str(e)) from e

        result = asdict(entry)
        root = Path(entry.path)

        if install_spec is not None and not (root / CONFIG_FILE).exists():
            try:
                plan = install(
                    root,
                    type_=install_spec.type,
                    language=install_spec.language,
                    ci=install_spec.ci,
                    name=entry.name,
                )
            except InstallError as e:
                self.registry.remove(entry.id)
                raise Invalid(str(e)) from e

            result["installed"] = plan.created
            result["report"] = plan.report()

            if self.registry.drafts is not None:
                self.registry.drafts.capture(entry.id, root)

        return result

    def sync(
        self,
        id: str,
        credentials: Optional[SourceCredentials] = None,
        reset: bool = False,
        clone: Optional[AbstractContextManager] = None,
    ) -> dict:
        """`clone` is held around the clone, only when the host cannot answer without one."""
        if reset:
            self.registry.drafts.clear(id)

        remote = self._remote(id, credentials)

        if remote is not None:
            return remote

        with clone or nullcontext():
            with auth.git_auth(credentials):
                entry, root = Workspaces(self.registry).refresh(id)

            if self.configs.adopt(id, root):
                log.info("configuration of %s taken from platform.toml", id)

            self._snapshot(id)

        return asdict(entry)

    def _remote(
        self, id: str, credentials: Optional[SourceCredentials]
    ) -> Optional[dict]:
        """Sync without a clone when the host answers what one would; None leaves it to the clone."""
        entry = self.registry.get(id)
        repo = GitUrl(entry.url).repo if entry.url else None
        reader = _reader(credentials, repo) if repo else None

        if reader is None or repo is None:
            return None

        try:
            with auth.git_auth(credentials):
                refs = remote_refs(entry.url)

            snapshot = RemoteSnapshot(self.registry, reader, repo, self.configs)

            if not snapshot.unchanged(id, refs):
                snapshot.take(id, refs)
        except rest.RateLimited:
            raise
        except ProviderError:
            log.warning(
                "sync of %s from the host failed; using the clone", id, exc_info=True
            )

            return None

        return asdict(self.registry.get(id))

    def _snapshot(self, id: str) -> None:
        try:
            SnapshotService(self.registry, self.configs).take(id)
        except Exception:
            log.warning("snapshot of %s failed", id, exc_info=True)

    def remove(self, id: str) -> None:
        entry = self.registry.get(id)
        SnapshotService(self.registry, self.configs).forget(id)
        self.registry.remove(id)
        Workspaces(self.registry).drop(id, Path(entry.path))

    def detail(self, id: str) -> dict:
        return AppFacts(self.registry, self.configs).detail(id)


def _reader(
    credentials: Optional[SourceCredentials], repo: str
) -> Optional[ReadsRepository]:
    if credentials is None or not credentials.kind:
        return None

    try:
        source = build_source_host(
            credentials.kind,
            repo,
            base_url=credentials.base_url,
            token=credentials.token,
            username=credentials.username,
        )
    except ConfigError:
        return None

    return source if isinstance(source, ReadsRepository) else None
