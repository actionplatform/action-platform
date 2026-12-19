"""Registering, listing, inspecting, refreshing and removing apps."""

from __future__ import annotations

import logging
from contextlib import AbstractContextManager, nullcontext
from dataclasses import asdict

from action_platform.core import rest
from action_platform.core.context import RepositoryRow
from action_platform.core.exception import ConfigError, ProviderError
from action_platform.core.files import CONFIG_FILE
from action_platform.core.flow.hosted.remote import remote_refs
from action_platform.core.scaffold.installer import InstallError, install
from action_platform.core.targets import parse_targets, version_from_ref
from action_platform.runtime.observability import report
from app.core.errors import InstallFailed, Invalid, NeedsInstall, ServiceError
from app.core.shared.urls import GitUrl
from app.repositories.workspace.registry import Entry, MissingManifest
from app.repositories.workspace.snapshots import SnapshotStore
from app.schemas import InstallSpec, SourceCredentials
from app.services.projects.apps.base import AppsBase
from app.services.workspace import git_auth as auth
from app.services.workspace.checkout import INSTALL_CLONE_TIMEOUT, Workspaces
from app.services.workspace.host import host_reader, host_repository
from app.services.workspace.remote_snapshot import RemoteSnapshot, branch_row
from app.services.workspace.snapshot import SnapshotService

log = logging.getLogger(__name__)


def latest_release(tags: list[str]) -> str | None:
    """The highest version among the root's release tags, None while there is none."""
    found = [
        (tuple(int(n) for n in v.split("-")[0].split("+")[0].split(".")), v)
        for v in (version_from_ref(t) for t in tags)
        if v and "-" not in v
    ]

    return max(found)[1] if found else None


def target_names(deploy: dict) -> str | None:
    """The deploy targets the manifest declares, by name, comma separated; None when it declares none."""
    try:
        names = [spec.name for spec in parse_targets(deploy)]
    except ConfigError:
        return None

    return ", ".join(names) or None


class AppInventory(AppsBase):
    def list(self, only: set[str] | None = None) -> list[dict]:
        """Every app — or the ones in `only` — with what the platform knows about it: the snapshot taken after the last change. Listing clones nothing."""
        entries = [e for e in self.registry.list() if only is None or e.id in only]
        snapshots = SnapshotStore(self.registry.store.database).get_many(
            e.id for e in entries
        )
        rows = []

        for entry in entries:
            row = asdict(entry)
            row["exists"] = bool(entry.url)
            row["branch"] = entry.checked_out
            row.update(self._summary(entry, snapshots.get(entry.id)))
            rows.append(row)

        return rows

    def _summary(self, entry: Entry, snapshot: tuple[dict, object] | None) -> dict:
        if snapshot is None:
            return {}

        data = snapshot[0]
        detail = data.get("detail") or {}
        project = detail.get("project") or {}
        deploy = detail.get("deploy") or {}

        return {
            "language": project.get("language"),
            "type": project.get("type"),
            "last_version": latest_release(data.get("tags") or [])
            or detail.get("last_version"),
            "branch": detail.get("branch") or entry.checked_out,
            "deploy_target": target_names(deploy),
        }

    def add(
        self,
        url: str,
        name: str | None,
        credentials: SourceCredentials | None = None,
        install_spec: InstallSpec | None = None,
    ) -> dict:
        known = self.registry.by_url(url.strip())

        with auth.git_auth(credentials):
            try:
                entry = Workspaces(self.registry).adopt(
                    url, name, require_manifest=install_spec is None
                )
            except MissingManifest as e:
                raise NeedsInstall(str(e)) from e

            result = asdict(entry)

            if install_spec is not None:
                result.update(self._install(entry, install_spec, known is None))

            self._snapshot(entry.id)

        return result

    def _install(self, entry: Entry, spec: InstallSpec, new: bool) -> dict:
        """The platform installed on a checkout of a repository that has none, kept as the app's pending edits; any failure unregisters an app it just added and answers a typed error naming the step and what was left behind."""
        left = (
            "no app was registered and the temporary clone was deleted"
            if new
            else f"{entry.name} stays registered as it was and the temporary clone was deleted"
        )

        try:
            return self._apply_install(entry, spec)
        except InstallError as e:
            self._forget(entry, new)

            raise Invalid(
                f"installing the platform on {entry.name} was refused: {e}; {left}"
            ) from e
        except ServiceError as e:
            self._forget(entry, new)
            e.args = (f"{e}; {left}",)

            raise
        except Exception as e:
            self._forget(entry, new)
            report(e)

            raise InstallFailed(
                f"installing the platform on {entry.name} failed: {type(e).__name__}: {e}; {left}"
            ) from e

    def _apply_install(self, entry: Entry, spec: InstallSpec) -> dict:
        with Workspaces(self.registry).scratch(
            entry.id, ensure=False, timeout=INSTALL_CLONE_TIMEOUT
        ) as (_, root):
            if (root / CONFIG_FILE).exists():
                return {}

            plan = install(
                root,
                type_=spec.type,
                language=spec.language,
                ci=spec.ci,
                name=entry.name,
            )

            if self.registry.drafts is not None:
                self.registry.drafts.capture(entry.id, root)

            return {"installed": plan.created, "report": plan.report()}

    def _forget(self, entry: Entry, new: bool) -> None:
        if new:
            self.registry.remove(entry.id)

    def sync(
        self,
        id: str,
        credentials: SourceCredentials | None = None,
        reset: bool = False,
        clone: AbstractContextManager | None = None,
    ) -> dict:
        """Metadata only: the host's API when it reads the repository, else `git ls-remote` updating the branches and tags of the snapshot. An app seen for the first time without host access is read once from a temporary clone, with `clone` held around it."""
        if reset:
            self.registry.drafts.clear(id)
            self.configs.forget_file(id)
            log.info(
                "reset applied to %s: pending edits dropped, platform.toml read again from the repository",
                id,
            )
        else:
            log.info("sync of %s without reset", id)

        found = self._follow(id, credentials)
        synced = self._synced(id, credentials, reset, clone)

        if found is None:
            return synced

        self._name_source(id, found.full_name)
        self._restate(id)

        return asdict(self.registry.get(id))

    def _synced(
        self,
        id: str,
        credentials: SourceCredentials | None,
        reset: bool,
        clone: AbstractContextManager | None,
    ) -> dict:
        remote = self._remote(id, credentials, reset)

        if remote is not None:
            return remote

        entry = self.registry.get(id)

        with auth.git_auth(credentials):
            refs = remote_refs(entry.url)

        if entry.checked_out not in refs.branches:
            entry.default_branch = (
                entry.default_branch
                if entry.default_branch in refs.branches
                else refs.default_branch or entry.default_branch
            )
            entry.branch = ""
            self.registry.register(entry)

        snapshots = SnapshotStore(self.registry.store.database)
        found = snapshots.get(id)

        if found is not None and not reset and not self.configs.held(id):
            data = found[0]

            if data.get("refs_digest") != refs.digest:
                data["branches"] = [branch_row(n, s) for n, s in refs.branches.items()]
                data["tags"] = sorted(refs.tags, reverse=True)
                data["refs_digest"] = refs.digest
                detail = data.get("detail") or {}

                if detail.get("branch") not in refs.branches:
                    detail["branch"] = self.registry.get(id).checked_out
                snapshots.set(id, data)

            return asdict(self.registry.get(id))

        with (
            clone or nullcontext(),
            auth.git_auth(credentials),
            Workspaces(self.registry).scratch(id) as (_, root),
        ):
            work = self.registry.get(id)

            if self.configs.adopt(
                id,
                root,
                not reset
                and (
                    work.branch not in ("", work.default_branch)
                    or CONFIG_FILE in self.registry.drafts.paths(id)
                ),
            ):
                log.info("configuration of %s taken from platform.toml", id)

            snapshot = SnapshotService(self.registry, self.configs).take(id, root)
            snapshot["refs_digest"] = refs.digest
            snapshots.set(id, snapshot)

        return asdict(self.registry.get(id))

    def _follow(
        self, id: str, credentials: SourceCredentials | None
    ) -> RepositoryRow | None:
        """The repository as its host names it now, the app's url moved to it after a rename or a transfer; None, the app untouched, when the host does not say."""
        entry = self.registry.get(id)
        repo = GitUrl(entry.url).repo if entry.url else None

        try:
            found = host_repository(credentials, repo)
        except Exception:
            log.warning(
                "repository name of %s not read from the host", id, exc_info=True
            )

            return None

        if found is None or repo is None:
            return None

        if found.full_name != repo:
            entry.url = (
                entry.url.replace(repo, found.full_name)
                if repo in entry.url
                else found.clone_url
            )
            self.registry.register(entry)
            log.info(
                "%s follows its repository from %s to %s", id, repo, found.full_name
            )

        return found

    def _restate(self, id: str) -> None:
        snapshots = SnapshotStore(self.registry.store.database)
        found = snapshots.get(id)

        if found is None:
            return

        entry = self.registry.get(id)
        data = found[0]
        detail = data.get("detail") or {}

        if (detail.get("url"), detail.get("default_branch")) == (
            entry.url,
            entry.default_branch,
        ):
            return

        data["detail"] = {
            **detail,
            "url": entry.url,
            "default_branch": entry.default_branch,
        }
        snapshots.set(id, data)

    def _name_source(self, id: str, name: str) -> None:
        data = self.configs.get(id) or {}
        host = data.get("source_host") or {}

        if host.get("repo") and host["repo"] != name:
            data["source_host"] = {**host, "repo": name}
            self.configs.set(id, data)

    def _remote(
        self, id: str, credentials: SourceCredentials | None, reset: bool = False
    ) -> dict | None:
        """Sync without a clone when the host answers what one would; None leaves it to the clone."""
        entry = self.registry.get(id)
        repo = GitUrl(entry.url).repo if entry.url else None
        reader = host_reader(credentials, repo) if repo else None

        if reader is None or repo is None:
            return None

        try:
            with auth.git_auth(credentials):
                refs = remote_refs(entry.url)

            snapshot = RemoteSnapshot(
                self.registry, reader, repo, self.configs, credentials
            )

            if reset or not snapshot.unchanged(id, refs):
                snapshot.take(id, refs, reset)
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
        SnapshotService(self.registry, self.configs).forget(id)
        self.registry.remove(id)
