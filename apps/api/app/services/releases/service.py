"""App › Releases: cut a release from a branch and preview the next version — through the code host's API when it writes commits and tags (`HostReleaser`), else the core's releaser on a clone made for the release and removed after it, with the configuration the platform keeps."""

import subprocess
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from action_platform.abc.source_host import ReadsRepository, ReadsTree, WritesRepository
from action_platform.core import extensions
from action_platform.core.context import Context
from action_platform.core.facade import ActionPlatform
from action_platform.core.files import CONFIG_FILE
from action_platform.core.flow.local import git
from action_platform.core.flow.sync import BehindError
from action_platform.core.release.components import resolve
from action_platform.core.release.hosted import Head, HostReleaser
from action_platform.core.release.release import STABLE_BRANCHES, ReleasePlan
from action_platform.core.release.tags import released_at
from action_platform.core.remote_view import HostView
from app.core.errors import AlreadyReleased, Gone, Invalid
from app.core.shared.urls import GitUrl
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.workspace.registry import Registry
from app.schemas import ReleaseRequest, SourceCredentials
from app.services.activity.back_merge import pending_note
from app.services.releases import next_steps
from app.services.workspace import git_auth as auth
from app.services.workspace.develop_sync import behind_on_host
from app.services.workspace.host import host_reader, host_refs
from app.services.workspace.scratch import scratch_clone


class ReleasesService:
    def __init__(
        self,
        registry: Registry,
        identity: Callable[[str], str] | None = None,
        env: dict[str, str] | None = None,
        configs: ConfigStore | None = None,
        identities: Callable[[str], Callable[[str], str] | None] | None = None,
    ) -> None:
        self.registry = registry
        self.identity = identity
        self.identities = identities
        self.env = env
        self.configs = configs or ConfigStore(registry.store.database)

    @contextmanager
    def _cloned(
        self, id: str, branch: str | None, credentials: SourceCredentials | None
    ) -> Iterator[ActionPlatform]:
        """The core's releaser on a clone of `branch` made for this call alone."""
        entry = self.registry.get(id)

        if not entry.url:
            raise Gone(f"{entry.name} has no remote to release from")

        if branch:
            try:
                git.check_ref(branch)
            except git.BadRef as e:
                raise Invalid(str(e)) from e

        try:
            with scratch_clone(entry.url, branch) as root:
                yield ActionPlatform(
                    config=auth.apply(self.configs.config(id, root), credentials),
                    repo_root=root,
                    identity=self.identity
                    or (self.identities(id) if self.identities else None),
                    env=self.env,
                )
        except subprocess.CalledProcessError as e:
            problem = (e.stderr or "").strip() or str(e)

            raise Invalid(
                f"cannot clone {branch or 'the default branch'} of {entry.name}: {problem}"
            ) from e

    @contextmanager
    def _hosted(
        self, id: str, branch: str | None, credentials: SourceCredentials | None
    ) -> Iterator[HostReleaser | None]:
        """The releaser through the code host for the branch's head, when the host reads trees and writes commits and tags and the repository has no components; None leaves it to a clone."""
        entry = self.registry.get(id)
        repo = GitUrl(entry.url).path if entry.url else None

        if not repo or credentials is None or not credentials.token:
            yield None
            return

        host = host_reader(credentials, repo)

        detect = getattr(host, "detect", None)

        if not (
            isinstance(host, ReadsTree)
            and isinstance(host, ReadsRepository)
            and callable(detect)
            and detect(entry.url)
        ):
            yield None
            return

        refs = host_refs(entry.url, credentials)
        name = branch or refs.default_branch or entry.default_branch
        sha = refs.branches.get(name or "")

        if not name or not sha:
            raise Invalid(f"{entry.name} has no branch {name} on its remote")

        with HostView(host, repo, name, at=sha) as files:
            config = auth.apply(
                self.configs.config_text(id, files.read_text(CONFIG_FILE)), credentials
            )

            if [c for c in config.components if c] or not isinstance(
                config.source_host, WritesRepository
            ):
                yield None
                return

            yield HostReleaser(
                config,
                config.source_host,
                host,
                repo,
                Head(name, sha, dict(refs.tags), refs),
                files,
                behind_on_host(host, repo, entry.url, credentials),
            )

    def release(
        self,
        id: str,
        body: ReleaseRequest,
        describe: Callable[[ReleasePlan], str | None] | None = None,
    ) -> dict:
        """`describe` writes the body the release pull request and the host release show above the changelog; None keeps the changelog alone. A branch behind the stable branch is refused, naming the back-merge pull request already open."""
        try:
            return self._release(id, body, describe)
        except BehindError as e:
            note = pending_note(self.registry.store.database, id)

            if not note:
                raise

            raise BehindError(e.base, e.stable, e.missing, note) from e

    def _release(
        self,
        id: str,
        body: ReleaseRequest,
        describe: Callable[[ReleasePlan], str | None] | None,
    ) -> dict:
        with auth.git_auth(body.credentials):
            if not body.component:
                with self._hosted(id, body.branch, body.credentials) as hosted:
                    if hosted is not None:
                        branches = (
                            set(hosted.head.refs.branches)
                            if hosted.head.refs
                            else set()
                        )
                        self._not_released(
                            [
                                t
                                for t, at in hosted.head.tags.items()
                                if at == hosted.head.sha
                            ],
                            "",
                            hosted.head.branch,
                            branches,
                        )
                        ctx = hosted.release(
                            level=body.level,
                            dry_run=body.dry_run,
                            name=body.name,
                            notes=body.notes,
                            latest=body.latest,
                            describe=describe,
                        )

                        if not body.dry_run:
                            extensions.current().after_release(ctx)

                        return self._result(ctx, body.dry_run, branches)

            with self._cloned(id, body.branch, body.credentials) as platform:
                branches = self._remote_branches(platform)
                self._not_released(
                    platform.repo.run(["tag", "--points-at", "HEAD"]).split(),
                    body.component or "",
                    platform.repo.branch,
                    branches,
                )
                ctx = platform.release(
                    level=body.level,
                    dry_run=body.dry_run,
                    component=body.component,
                    name=body.name,
                    notes=body.notes,
                    latest=body.latest,
                    describe=describe,
                )

        return self._result(ctx, body.dry_run, branches)

    @staticmethod
    def _remote_branches(platform: ActionPlatform) -> set[str]:
        """The branches of origin among the stable ones and develop, the only ones the next steps name; none when origin does not answer."""
        names = (*sorted(STABLE_BRANCHES), next_steps.DEVELOP)
        listed = platform.repo.attempt(["ls-remote", "--heads", "origin", *names])

        if listed.returncode:
            return set()

        return {
            line.split("refs/heads/", 1)[1]
            for line in listed.stdout.splitlines()
            if "refs/heads/" in line
        }

    @staticmethod
    def _not_released(
        tags: list[str], component: str, branch: str, branches: set[str]
    ) -> None:
        """Refuse a release of a commit that already carries a version tag of the same series, naming what to call instead."""
        tag = released_at(tags, component, branch not in STABLE_BRANCHES)

        if tag:
            raise AlreadyReleased(
                branch, tag, next_steps.after_released(branch, branches)
            )

    @staticmethod
    def _result(ctx: Context, dry_run: bool, branches: set[str]) -> dict:
        prerelease = ctx.branch not in STABLE_BRANCHES
        next_step = next_steps.after_release(ctx.branch, prerelease, branches)

        return {
            "current": ctx.current_version,
            "next": ctx.next_version,
            "changelog": ctx.changelog,
            "branch": ctx.branch,
            "prerelease": prerelease,
            "dry_run": dry_run,
            "steps": ctx.steps,
            **({"pull_request": ctx.pull_request} if ctx.pull_request else {}),
            **({"warnings": ctx.warnings} if ctx.warnings else {}),
            **({"next_step": next_step} if next_step else {}),
        }

    def next_version(
        self,
        id: str,
        level: str,
        branch: str | None,
        component: str | None,
        credentials: SourceCredentials | None = None,
    ) -> dict:
        with auth.git_auth(credentials):
            if not component:
                with self._hosted(id, branch, credentials) as hosted:
                    if hosted is not None:
                        return self._preview(hosted, level, None, hosted.head.branch)

            with self._cloned(id, branch, credentials) as platform:
                return self._preview(
                    platform.releaser, level, component, platform.repo.branch
                )

    @staticmethod
    def _preview(releaser, level: str, component: str | None, branch: str) -> dict:
        return {
            "current": releaser.current_version(
                resolve(releaser.config.components, component)
            ),
            "next": releaser.next_version(level, component=component, branch=branch),
            "branch": branch,
            "prerelease": branch not in STABLE_BRANCHES,
        }
