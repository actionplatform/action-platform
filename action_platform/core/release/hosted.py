"""A release cut through the code host's API, without a clone: the version from the host's tags, the changelog from its commits, the version files committed and the tag made by the host.

The files at the branch's head come from a `RepoView`; the version files are bumped in its materialized copy with the same code a local release runs. On an unprotected branch the files that changed are committed on it. On a protected one they are committed on `release/<version>`, merged through a pull request once its required checks pass, and the tag is made on the merge commit.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from action_platform.abc.source_host import ReadsRepository, WritesRepository
from action_platform.core.config import Config
from action_platform.core.context import Context, Deferred
from action_platform.core.exception import BranchProtected, ReleaseError
from action_platform.core.files import CHANGELOG_FILE, LAST_VERSION_FILE
from action_platform.core.flow.gitflow import Missing
from action_platform.core.flow.hosted.remote import RemoteRefs
from action_platform.core.flow.sync import BehindError, listed, stable_of
from action_platform.core.release import changelog, promotions
from action_platform.core.release.components import Component, resolve
from action_platform.core.release.landing import (
    Landing,
    differs,
    protected,
    release_branch,
    resumed,
)
from action_platform.core.release.release import (
    STABLE_BRANCHES,
    ReleasePlan,
    Releaser,
    synced_from,
)
from action_platform.core.release.versioning import Version, VersionFiles
from action_platform.core.repo_view import RepoView
from action_platform.runtime.logging import logger


@dataclass
class Head:
    """The branch a release is cut from, the commit it points at, every tag of the remote with the commit it points at, and the remote's refs when they were read."""

    branch: str
    sha: str
    tags: dict[str, str]
    refs: RemoteRefs | None = None


class HostReleaser(Releaser):
    def __init__(
        self,
        config: Config,
        host: WritesRepository,
        reader: ReadsRepository,
        repo: str,
        head: Head,
        files: RepoView,
        behind: Callable[[str, str], list[Missing]] | None = None,
    ) -> None:
        if config.source_host is None:
            raise ReleaseError("a release through the host needs [source_host]")

        self.config = config
        self.source = config.source_host
        self.host = host
        self.reader = reader
        self.name = repo
        self.head = head
        self.files = files
        self.behind = behind
        self.pull_request: str | None = None

    def context(
        self,
        dry_run: bool = False,
        stage: str | None = None,
        component: Component | None = None,
    ) -> Context:
        return Context(
            repo_root=Deferred(self.files.materialize),
            branch=self.head.branch,
            current_version=self.current_version(component or Component()),
            dry_run=dry_run,
            stage=stage or "",
            files=self.files,
        )

    def _tags(self, prefix: str) -> list[str]:
        return [t for t in self.head.tags if t.startswith(prefix)]

    def current_version(self, component: Component) -> str:
        if not self._tags(component.tag_prefix):
            return "0.0.0"

        text = self.files.read_text(LAST_VERSION_FILE)

        return text.strip() if text and text.strip() else "0.0.0"

    def _next(
        self, current: str, level: str, prerelease: bool, component: Component
    ) -> str:
        prefix = component.tag_prefix[:-1]
        taken = [t[len(prefix) :] for t in self._tags(prefix)]

        return self.config.release_strategy.next(current, level, prerelease, taken)

    def next_version(
        self,
        level: str,
        prerelease: bool | None = None,
        component: str | None = None,
        branch: str | None = None,
    ) -> str:
        return super().next_version(
            level, prerelease, component, branch or self.head.branch
        )

    def since(self, component: Component) -> str | None:
        """The highest version tagged for `component`; the release's commits are the ones after it."""
        found = [
            (Version.parse(t[len(component.tag_prefix) :]), t)
            for t in self._tags(component.tag_prefix)
            if Version.is_valid(t[len(component.tag_prefix) :])
        ]

        return max(found)[1] if found else None

    def plan(
        self,
        level: str,
        prerelease: bool | None = None,
        component: str | None = None,
    ) -> ReleasePlan:
        comp = resolve(self.config.components, component)

        if comp.name or [name for name in self.config.components if name]:
            raise ReleaseError(
                "a repository with components is released from a checkout"
            )

        current = self.current_version(comp)

        if prerelease is None:
            prerelease = self.head.branch not in STABLE_BRANCHES

        next_version = self._next(current, level, prerelease, comp)
        tag = comp.tag(next_version)

        if next_version == current:
            raise ReleaseError(f"{current} is already the current version")

        if tag in self.head.tags:
            raise ReleaseError(f"tag {tag} already exists")

        if synced_from(self.head.branch):
            self._synced(self.head.branch)

        through = (
            release_branch(comp.name, next_version)
            if protected(self.head.branch)
            else None
        )

        if self.head.branch in STABLE_BRANCHES:
            promotions.guard(self.host, self.name, self.head.branch, through)

        since = self.since(comp)
        rows = (
            self.reader.compare(self.name, self.head.tags[since], self.head.sha)
            if since
            else self.reader.commits(self.name, self.head.sha, 100)
        )
        commits = [r.subject for r in rows]

        return ReleasePlan(
            component=comp,
            current=current,
            next=next_version,
            tag=tag,
            prerelease=prerelease,
            changelog=self.config.changelog.render(next_version, commits),
            commits=commits,
            base=self.head.branch,
            through=through,
            since=since,
        )

    def _synced(self, base: str) -> None:
        """Refuse when the stable branch has commits `base` lacks: `behind` answers which; without it, the commits but merges the host's compare lists."""
        stable = stable_of(self.head.refs.branches) if self.head.refs else None

        if stable is None:
            return

        missing = (
            self.behind(base, stable)
            if self.behind
            else listed(self.reader, self.name, self.head.sha, stable)
        )

        if missing:
            raise BehindError(base, stable, missing)

    def apply(self, plan: ReleasePlan) -> Context:
        ctx = self.context(component=plan.component)
        ctx.next_version = plan.next
        ctx.changelog = plan.changelog
        message = f"chore(release): {plan.component.label(plan.next)}"

        landing: Landing | None = None

        if plan.through is None:
            changed, added = self._bumped(plan)

            try:
                sha = self.host.commit_files(
                    self.head.branch, self.head.sha, message, changed, added
                )
            except BranchProtected as e:
                raise ReleaseError(
                    f"the host refuses a direct commit on {self.head.branch}, which git-flow leaves open: {e}"
                ) from e
        else:
            sha, landing = self._merged(ctx, plan, message)

        self.host.tag_commit(plan.tag, sha, plan.tag)
        self._publish(ctx, plan)

        if landing is not None and plan.through:
            left_behind = landing.drop(plan.through)

            if left_behind:
                ctx.warnings.append(left_behind)

        return ctx

    def _merged(
        self, ctx: Context, plan: ReleasePlan, message: str
    ) -> tuple[str, Landing]:
        """The bump committed on `release/<version>`, merged into the base through a pull request once its required checks pass; the merge commit, and the landing that deletes the branch once it is tagged."""
        landing = Landing(
            self.source,
            self.config.merge_methods,
            self.head.refs,
            ci_required=self.config.ci_required,
        )
        landing.check(plan.base)
        branch = plan.through or ""
        changed, added = self._bumped(plan)
        left = (self.head.refs.branches if self.head.refs else {}).get(branch)

        if left is None:
            self.host.commit_files(
                branch, self.head.sha, message, changed, added, create=True
            )
        else:
            wrong = differs(
                lambda path: self.reader.file(self.name, left, path),
                changed,
                plan.next,
            )

            if wrong:
                raise resumed(branch, wrong)

            logger.info("continuing from %s, left by an earlier run", branch)
        opened = self.source.open_pr(
            ctx, base=plan.base, head=branch, title=message, body=plan.presented
        )
        ctx.pull_request = self.pull_request = opened.url
        return landing.land(opened.number), landing

    def _bumped(self, plan: ReleasePlan) -> tuple[dict[str, str], frozenset[str]]:
        """The files a release writes, bumped in the materialized head with the code a local release runs: path → new text, and which of them are new."""
        root = self.files.materialize()
        new = frozenset(
            name
            for name in (LAST_VERSION_FILE, CHANGELOG_FILE)
            if not (root / name).is_file()
        )
        versions = VersionFiles(root, LAST_VERSION_FILE)
        versions.write(plan.next)
        changelog.prepend(root / CHANGELOG_FILE, plan.changelog)
        touched = [LAST_VERSION_FILE, CHANGELOG_FILE, *versions.sync(plan.next)]

        return {
            path: (root / path).read_text(encoding="utf-8")
            for path in dict.fromkeys(touched)
        }, new
