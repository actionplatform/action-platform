"""A release cut through the code host's API, without a clone: the version from the host's tags, the changelog from its commits, the version files committed and the tag made by the host.

The files at the branch's head come from a `RepoView`; the version files are bumped in its materialized copy with the same code a local release runs, and the files that changed are committed on the branch. When the host refuses the branch, the commit goes on `release/<version>` with a pull request back, and the tag is made on that commit.
"""

from __future__ import annotations

from dataclasses import dataclass

from action_platform.abc.source_host import ReadsRepository, WritesRepository
from action_platform.core.config import Config
from action_platform.core.context import Context, Deferred
from action_platform.core.exception import BranchProtected, ReleaseError
from action_platform.core.files import CHANGELOG_FILE, LAST_VERSION_FILE
from action_platform.core.release import changelog
from action_platform.core.release.components import Component, resolve
from action_platform.core.release.release import (
    STABLE_BRANCHES,
    ReleasePlan,
    Releaser,
)
from action_platform.core.release.versioning import Version, VersionFiles
from action_platform.core.repo_view import RepoView


@dataclass
class Head:
    """The branch a release is cut from, the commit it points at, and every tag of the remote with the commit it points at."""

    branch: str
    sha: str
    tags: dict[str, str]


class HostReleaser(Releaser):
    def __init__(
        self,
        config: Config,
        host: WritesRepository,
        reader: ReadsRepository,
        repo: str,
        head: Head,
        files: RepoView,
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
        )

    def apply(self, plan: ReleasePlan) -> Context:
        ctx = self.context(component=plan.component)
        ctx.next_version = plan.next
        ctx.changelog = plan.changelog
        changed, added = self._bumped(plan)
        message = f"chore(release): {plan.component.label(plan.next)}"

        try:
            sha = self.host.commit_files(
                self.head.branch, self.head.sha, message, changed, added
            )
        except BranchProtected:
            branch = f"release/{plan.next}"
            sha = self.host.commit_files(
                branch, self.head.sha, message, changed, added, create=True
            )
            opened = self.source.open_pr(
                ctx,
                base=self.head.branch,
                head=branch,
                title=message,
                body=plan.changelog,
            )
            self.pull_request = opened.url

        self.host.tag_commit(plan.tag, sha, plan.tag)

        self.source.create_release(
            ctx,
            tag=plan.tag,
            notes=plan.changelog,
            prerelease=plan.prerelease,
            name=plan.name,
            latest=plan.latest,
        )

        for runner in self.config.ci:
            run = runner.trigger(
                ctx, job=self.config.project_name, params={"version": plan.next}
            )

            if not runner.wait(ctx, run).ok:
                raise ReleaseError(f"CI {runner.name} failed")

        return ctx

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
