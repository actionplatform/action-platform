"""App › Releases › Readiness: can this release reach this stage? The core's checks on the files at the tag, read through the code host, stored per release and stage, and the gate a deploy passes through."""

from __future__ import annotations

import logging
import subprocess
from collections.abc import Callable
from typing import Any

from action_platform.abc.ci_runner import CIRunner
from action_platform.core.context import Check
from action_platform.core.exception import ActionPlatformError
from action_platform.core.facade import ActionPlatform
from action_platform.core.files import CONFIG_FILE
from action_platform.core.flow.gitflow import Missing
from action_platform.core.flow.sync import listed, stable_of
from action_platform.core.release import promotions
from action_platform.core.release.tags import join_tag
from app.core.db.database import Database
from app.core.db.models import App, Release
from app.core.errors import Conflict, Invalid, NotFound, ReadinessPending
from app.core.shared.urls import GitUrl
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.releases import ReadinessStore, ReleaseStore, verdict
from app.repositories.workspace.registry import Registry
from app.schemas import SourceCredentials
from app.services.integrations.plugins.connections import ConnectionGuard
from app.services.jobs import JobQueue
from app.services.jobs.kinds import Kind
from app.services.workspace import git_auth as auth
from app.services.workspace.host import host_reader, host_refs
from app.services.workspace.views import ReleaseFiles

log = logging.getLogger(__name__)


def is_prerelease(tag: str) -> bool:
    return "-" in tag.rpartition("/")[2]


class ReadinessService:
    def __init__(
        self,
        registry: Registry,
        identity: Callable[[str], str] | None = None,
        env: dict[str, str] | None = None,
        configs: ConfigStore | None = None,
        credentials: SourceCredentials | None = None,
        ci: list[CIRunner] | None = None,
        guard: ConnectionGuard | None = None,
    ) -> None:
        self.registry = registry
        self.ci = list(ci or [])
        self.identity = identity
        self.env = env
        self.guard = guard or ConnectionGuard(env or {}, False)
        self.configs = configs or ConfigStore(registry.store.database)
        self.credentials = credentials

    def check(
        self,
        id: str,
        tag: str,
        stage: str,
        shape: str | None = None,
        scopes: list[dict[str, Any]] | None = None,
        strategy: str | None = None,
    ) -> list[Check]:
        with ReleaseFiles(self.registry, self.credentials).at_tag(id, tag) as files:
            config = auth.apply(
                self.configs.config_text(id, files.read_text(CONFIG_FILE)),
                self.credentials,
            )
            config.ci = [*config.ci, *self.ci]

            if scopes:
                config._scopes_spec = scopes

            self.guard.check(config.targets)
            tool = ActionPlatform(
                config=config,
                files=files,
                identity=self.identity,
                env=self.env,
            )

            checks = tool.check_readiness(
                stage, version=files.ref, shape=shape, strategy=strategy
            )

        try:
            synced = self._synced(id, tag)
        except (ActionPlatformError, OSError, subprocess.CalledProcessError) as e:
            log.info("readiness of %s: develop sync not checked: %s", tag, e)
            synced = None

        return checks + ([synced] if synced else [])

    def _synced(self, id: str, tag: str) -> Check | None:
        """Whether the tag holds every commit the host's compare shows on the stable branch, merge commits left out. A warning, never a block: a pre-release deployed undoes what it lacks; a stable tag the stable branch moved past needs a new patch release."""
        entry = self.registry.get(id)
        repo = GitUrl(entry.url).path if entry.url else ""
        reader = host_reader(self.credentials, repo)

        if reader is None or not entry.url:
            return None

        refs = host_refs(entry.url, self.credentials)
        stable = stable_of(refs.branches)
        name = next((n for n in (tag, f"v{tag.lstrip('v')}") if n in refs.tags), None)

        if stable is None or name is None:
            return None

        missing = listed(reader, repo, refs.tags[name], stable)

        if not is_prerelease(name):
            return _ahead(name, stable, missing)

        return Check(
            "synced",
            not missing,
            f"{name} lacks {len(missing)} commit(s) of {stable}: "
            + "; ".join(f"{m.sha[:7]} {m.subject}" for m in missing[:5])
            if missing
            else f"{name} holds every commit of {stable}",
            level="static",
            severity="warning",
            fix=f"Sync develop (merge {stable} into develop) and cut a new release"
            if missing
            else None,
        )


def _ahead(name: str, stable: str, missing: list[Missing]) -> Check:
    return Check(
        "synced",
        not missing,
        promotions.ahead(name, stable, missing)
        if missing
        else f"{stable} is at {name}",
        level="static",
        severity="warning",
        fix=promotions.ahead_fix(stable) if missing else None,
    )


class ReadinessRequests:
    """What the API does with readiness: queue a check per stage, read what the worker stored, refuse a deploy the checks failed."""

    def __init__(self, database: Database, queue: JobQueue) -> None:
        self.database = database
        self.queue = queue

    def release_of(self, app: App, tag: str) -> tuple[str, str]:
        with self.database.session() as db:
            release = ReleaseStore(db).get(app.id, tag)

            if release is None:
                raise NotFound(f"no release {tag}")

            return release.id, release.tag

    def request(
        self,
        organization_id: str,
        app: App,
        release_id: str,
        tag: str,
        stages: tuple[str, ...],
        user_id: Any = None,
        strategy: str | None = None,
    ) -> list[str]:
        ids: list[str] = []

        for stage in stages:
            job = self.queue.enqueue(
                Kind.READINESS,
                {
                    "path": f"apps/{app.registry_id}/readiness",
                    "method": "POST",
                    "body": {
                        "tag": tag,
                        "stage": stage,
                        **({"strategy": strategy} if strategy else {}),
                    },
                    "registry_id": app.registry_id,
                    "organization_id": organization_id,
                    "app_id": app.id,
                    "release_id": release_id,
                    "user_id": user_id,
                },
                organization_id=organization_id,
                app_id=app.id,
                dedupe_key=f"readiness:{tag}:{stage}",
            )
            ids.append(job.id)

            with self.database.session() as db:
                release = db.get(Release, release_id)

                if release is None:
                    raise NotFound(f"no release {tag}")

                ReadinessStore(db).queued(release, stage, job.id)

        return ids

    def of(self, app: App, tag: str) -> list[dict[str, Any]]:
        with self.database.session() as db:
            release = ReleaseStore(db).get(app.id, tag)

            if release is None:
                raise NotFound(f"no release {tag}")

            store = ReadinessStore(db)

            return [self.view(row) for row in store.for_release(release.id)]

    @staticmethod
    def view(row: Any) -> dict[str, Any]:
        return {
            "stage": row.stage,
            "status": row.status,
            "verdict": verdict(row),
            "ok": row.ok,
            "checks": ReadinessStore.checks_of(row),
            "job_id": row.job_id,
            "checked_at": row.checked_at,
            "updated_at": row.updated_at,
        }

    @staticmethod
    def _named(releases: ReleaseStore, app: App, version: str) -> Release | None:
        """The release a deploy names: a tag, a bare version of the root, or the one component release at that version; several components at the same version are ambiguous."""
        bare = version.lstrip("v")
        release = releases.get(app.id, version) or releases.get(
            app.id, join_tag("", bare)
        )

        if release is not None:
            return release

        found = releases.by_version(app.id, bare)

        if len(found) > 1:
            tags = ", ".join(r.tag for r in found)

            raise Conflict(
                f"{version} is released by more than one component ({tags}): name the tag to deploy"
            )

        return found[0] if found else None

    def ensure_checked(
        self,
        organization_id: str,
        app: App,
        version: str | None,
        stage: str,
        user_id: Any = None,
    ) -> str | None:
        """Queue the readiness check of the release for `stage` when it was never checked there, so a deploy leaves a verdict; the job id, or None when one exists or there is no such release."""
        if not version:
            return None

        with self.database.session() as db:
            release = self._named(ReleaseStore(db), app, version)

            if release is None or ReadinessStore(db).get(release.id, stage) is not None:
                return None

            release_id, tag = release.id, release.tag

        return self.request(
            organization_id, app, release_id, tag, (stage,), user_id=user_id
        )[0]

    def assert_deployable(
        self,
        app: App,
        version: str | None,
        stage: str,
        force: bool,
        guarded: bool = False,
        organization_id: str | None = None,
        user_id: Any = None,
    ) -> None:
        """A deploy of a release whose readiness for `stage` failed is refused unless forced. On a `guarded` scope (criticality medium or above) a deploy also names a release the platform knows, and one never checked there is checked first: the check is queued and the deploy refused until it passes. Elsewhere a release never checked, or still being checked, passes."""
        if force:
            return

        if not version:
            if guarded:
                raise Invalid(
                    f"{stage} is of criticality medium or above: a deploy there names the release to ship"
                )

            return

        with self.database.session() as db:
            release = self._named(ReleaseStore(db), app, version)

            if release is None:
                if guarded:
                    raise Conflict(
                        f"{version} is not a release of {app.name} the platform knows: sync the app, then deploy"
                    )

                return

            row = ReadinessStore(db).get(release.id, stage)
            found = verdict(row) if row is not None else None
            release_id, tag = release.id, release.tag

            if found == "blocked" and row is not None:
                blocking = [
                    c
                    for c in ReadinessStore.checks_of(row)
                    if not c.get("ok") and c.get("severity", "error") == "error"
                ]
                reasons = "; ".join(
                    f"{c.get('id')}: {c.get('detail')}" for c in blocking[:3]
                )

                raise Conflict(
                    f"{tag} is not deployable to {stage} — {reasons}. Fix it and re-check, or force the deploy."
                )

        if not guarded or found == "ok":
            return

        if found is None and organization_id is not None:
            self.request(organization_id, app, release_id, tag, (stage,), user_id)

        raise ReadinessPending(
            f"{tag} has no passing readiness check for {stage} yet: the check is running; deploy again once it passes"
        )
