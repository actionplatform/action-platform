"""A release: bump the version, write the changelog, commit, tag, push, publish — planned first, applied second. On a protected branch the commit goes through a pull request (`landing`) and the tag on its merge commit."""

from __future__ import annotations

import subprocess
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path, PurePath

from action_platform.abc.source_host import UpdatesPullRequests
from action_platform.core.config import Config
from action_platform.core.context import Context, PRRef
from action_platform.core.exception import ActionPlatformError, ReleaseError
from action_platform.core.files import CHANGELOG_FILE, LAST_VERSION_FILE
from action_platform.core.flow import gitflow
from action_platform.core.flow.hosted.remote import RemoteRefs, remote_refs
from action_platform.core.flow.local.repo.sync import SyncError
from action_platform.core.flow.local.repository import Repository
from action_platform.core.flow.sync import guard
from action_platform.core.release import changelog, promotions
from action_platform.core.release.components import Component, resolve
from action_platform.core.release.landing import (
    Landing,
    differs,
    protected,
    release_branch,
    resumed,
    steps,
)
from action_platform.core.release.versioning import VersionFiles
from action_platform.core.wiring import slot, wired
from action_platform.runtime.logging import logger

STABLE_BRANCHES = {"main", "master"}


@dataclass
class ReleasePlan:
    component: Component
    current: str
    next: str
    tag: str
    prerelease: bool
    changelog: str
    commits: list[str] = field(default_factory=list)
    name: str | None = None
    latest: bool = True
    base: str = ""
    through: str | None = None
    since: str | None = None
    body: str | None = None
    untagged: str | None = None

    @property
    def presented(self) -> str:
        """What the release pull request and the host release show: the body when one was written, with the changelog below it; the changelog alone otherwise. CHANGELOG.md always gets the changelog alone."""
        return changelog.presented(self.body, self.changelog)

    @property
    def steps(self) -> list[str]:
        if self.untagged is not None:
            return [
                f"tag {self.untagged[:12]}, the commit of {self.base} that brought {self.next}, {self.tag}",
                f"publish the release {self.tag}",
            ]

        return steps(self.base, self.through, self.tag)


def synced_from(branch: str) -> bool:
    """Whether a release from `branch` must hold every commit of the stable branch: any branch but the stable ones and `support/*`, which leaves the stable line on purpose."""
    return (
        bool(branch)
        and branch not in STABLE_BRANCHES
        and gitflow.kind_of(branch) != "support"
    )


@slot("releaser")
class Releaser:
    def __init__(self, config: Config, repo: Repository | Path) -> None:
        self.config = config
        self.repo = repo if isinstance(repo, Repository) else Repository(repo)

    def context(
        self,
        dry_run: bool = False,
        stage: str | None = None,
        component: Component | None = None,
    ) -> Context:
        branch = self.repo.branch

        return Context(
            repo_root=self.repo.path,
            remote_url=self.repo.remote_url(),
            branch=branch,
            current_version=self.current_version(component or Component()),
            dry_run=dry_run,
            stage=stage or "",
        )

    def plan(
        self,
        level: str,
        prerelease: bool | None = None,
        component: str | None = None,
    ) -> ReleasePlan:
        """Everything the release would do, without touching the repository."""
        comp = resolve(self.config.components, component)
        ctx = self.context(component=comp)

        if not self.repo.is_clean():
            raise ReleaseError("working tree is dirty")

        left = self._untagged(comp, ctx)

        if left is not None:
            return left

        if prerelease is None:
            prerelease = ctx.branch not in STABLE_BRANCHES

        next_version = self._next(ctx.current_version, level, prerelease, comp)
        tag = comp.tag(next_version)

        if next_version == ctx.current_version:
            raise ReleaseError(f"{ctx.current_version} is already the current version")

        if tag in self.repo.tags() or self.repo.remote_tag_exists(tag):
            raise ReleaseError(f"tag {tag} already exists")

        if synced_from(ctx.branch):
            self._synced(ctx.branch)

        through = (
            release_branch(comp.name, next_version) if protected(ctx.branch) else None
        )

        if ctx.branch in STABLE_BRANCHES:
            promotions.guard(
                self.config.source_host,
                getattr(self.config.source_host, "repo", None),
                ctx.branch,
                through,
            )

        since = self.repo.latest_tag(match=comp.tag_glob)
        commits = self.repo.commits_since(since, paths=comp.pathspecs())

        return ReleasePlan(
            component=comp,
            current=ctx.current_version,
            next=next_version,
            tag=tag,
            prerelease=prerelease,
            changelog=self.config.changelog.render(next_version, commits),
            commits=commits,
            base=ctx.branch,
            through=through,
            since=since,
        )

    def _untagged(self, comp: Component, ctx: Context) -> ReleasePlan | None:
        """The release a pull request merged outside the release job left on a stable branch: `LAST_VERSION` holds a version whose tag exists neither here nor on origin. The commit that brought it gets the tag; nothing is bumped again."""
        current = ctx.current_version

        if ctx.branch not in STABLE_BRANCHES or current == "0.0.0":
            return None

        tag = comp.tag(current)

        if tag in self.repo.tags() or self.repo.remote_tag_exists(tag):
            return None

        version_file = (comp.dir(self.repo.path) / LAST_VERSION_FILE).relative_to(
            self.repo.path
        )
        commit = self.repo.run(
            [
                "log",
                "-1",
                "--first-parent",
                "--format=%H",
                "--",
                version_file.as_posix(),
            ]
        )

        if not commit:
            return None

        since = self.repo.latest_tag(match=comp.tag_glob)
        span = f"{since}..{commit}" if since else commit
        commits = [
            line
            for line in self.repo.run(
                ["log", span, "--pretty=format:%s", "--", *comp.pathspecs()]
            ).split("\n")
            if line
        ]
        logger.info("%s is on %s without its tag %s", current, ctx.branch, tag)

        return ReleasePlan(
            component=comp,
            current=current,
            next=current,
            tag=tag,
            prerelease=False,
            changelog=self.config.changelog.render(current, commits),
            commits=commits,
            base=ctx.branch,
            since=since,
            untagged=commit,
        )

    def _tag_untagged(self, plan: ReleasePlan) -> Context:
        """Tag and publish the commit `plan.untagged`, the release already merged."""
        ctx = self.context(component=plan.component)
        ctx.next_version = plan.next
        ctx.changelog = plan.changelog
        self.repo.run(["tag", "-a", plan.tag, "-m", plan.tag, plan.untagged or ""])

        try:
            self.repo.push_tag(plan.tag)
        except (subprocess.CalledProcessError, OSError) as e:
            self.repo.delete_tag(plan.tag)
            raise ReleaseError(
                f"could not push {plan.tag}, nothing was published: {_stderr(e) or e}"
            ) from e

        self._publish(ctx, plan)

        return ctx

    def apply(self, plan: ReleasePlan) -> Context:
        """Write, commit, tag, push and publish `plan`; every step that fails undoes what came before it. A protected base gets the commit through a pull request; a release already merged without its tag only gets the tag."""
        if plan.untagged is not None:
            return self._tag_untagged(plan)

        if plan.through is not None:
            return self._land(plan)

        comp = plan.component
        ctx = self.context(component=comp)
        ctx.next_version = plan.next
        ctx.changelog = plan.changelog
        where = comp.dir(self.repo.path)
        files = VersionFiles(where, LAST_VERSION_FILE)
        had_changelog = (where / CHANGELOG_FILE).exists()

        files.write(plan.next)
        changelog.prepend(where / CHANGELOG_FILE, plan.changelog)
        synced = files.sync(plan.next)
        touched = touched_files(
            where.relative_to(self.repo.path),
            (LAST_VERSION_FILE, CHANGELOG_FILE, *synced),
        )

        try:
            self.repo.add(touched)
            self.repo.commit(f"chore(release): {comp.label(plan.next)}")
        except (subprocess.CalledProcessError, OSError) as e:
            self._undo_writes(touched, had_changelog, where)
            raise ReleaseError(
                f"could not commit the release: {_stderr(e) or e}"
            ) from e

        self.repo.tag(plan.tag)

        try:
            self.repo.push()
            self.repo.push_tag(plan.tag)
        except (subprocess.CalledProcessError, OSError) as e:
            self.repo.delete_tag(plan.tag)
            self.repo.reset_hard("HEAD~1")
            raise ReleaseError(
                f"could not push the release, nothing was published: {_stderr(e) or e}"
            ) from e

        self._publish(ctx, plan)

        return ctx

    def _publish(self, ctx: Context, plan: ReleasePlan) -> None:
        if self.config.source_host:
            self.config.source_host.create_release(
                ctx,
                tag=plan.tag,
                notes=plan.presented,
                prerelease=plan.prerelease,
                name=plan.name,
                latest=plan.latest,
            )

        for runner in self.config.ci:
            run = runner.trigger(
                ctx, job=self.config.project_name, params={"version": plan.next}
            )
            result = runner.wait(ctx, run)

            if not result.ok:
                raise ReleaseError(f"CI {runner.name} failed")

    def _synced(self, base: str) -> None:
        """Refuse when the stable branch on origin has commits `base` lacks."""
        stable = next(
            (b for b in gitflow.STABLE if self.repo.remote_branch_exists(b)), None
        )

        if stable is None:
            return

        tracking = f"refs/remotes/origin/{stable}"
        self.repo.attempt(
            [
                "fetch",
                "--quiet",
                "--no-tags",
                "origin",
                f"+refs/heads/{stable}:{tracking}",
            ]
        )

        if self.repo.attempt(["rev-parse", "--verify", "--quiet", tracking]).returncode:
            return

        guard(self.repo, base, stable, ("HEAD", tracking))

    def _refs(self) -> RemoteRefs | None:
        try:
            return remote_refs(self.repo.remote_url())
        except SyncError:
            return None

    def _continue(self, plan: ReleasePlan, branch: str, touched: list[str]) -> None:
        """Take up `branch` as an earlier run left it on the remote, when it holds the bump just written; refused otherwise."""
        remote = f"refs/remotes/origin/{branch}"
        self.repo.run(["fetch", "--quiet", "origin", f"+refs/heads/{branch}:{remote}"])
        bumped = {
            path: (self.repo.path / path).read_text(encoding="utf-8")
            for path in touched
        }
        wrong = differs(
            lambda path: _shown(self.repo.attempt(["show", f"{remote}:{path}"])),
            bumped,
            plan.next,
        )

        if wrong:
            raise resumed(branch, wrong)

        logger.info("continuing from %s, left by an earlier run", branch)
        self.repo.run(["reset", "--quiet", "--hard", remote])
        self.repo.run(["config", f"branch.{branch}.remote", "origin"])
        self.repo.run(["config", f"branch.{branch}.merge", f"refs/heads/{branch}"])

    def _opened(self, left: bool, branch: str, base: str) -> PRRef | None:
        """The pull request an earlier run opened from `branch` into `base`, when it is still open."""
        source = self.config.source_host

        if not left or not isinstance(source, UpdatesPullRequests):
            return None

        try:
            found = source.open_pull_request_for(
                getattr(source, "repo", ""), branch, base
            )
        except ActionPlatformError as e:
            logger.warning(
                "could not look up the open pull request of %s: %s", branch, e
            )

            return None

        if found is not None:
            logger.info("continuing the release pull request #%s", found.number)

        return found

    def _land(self, plan: ReleasePlan) -> Context:
        """`plan` on `release/<version>`, pushed, merged into the base through a pull request once its required checks pass, the merge commit tagged; the base branch is never pushed."""
        source = self.config.source_host

        if source is None:
            raise ReleaseError(
                f"{plan.base} is protected: a release reaches it through a pull request, which needs [source_host] in platform.toml"
            )

        landing = Landing(
            source,
            self.config.merge_methods,
            self._refs(),
            ci_required=self.config.ci_required,
        )
        landing.check(plan.base)
        branch = plan.through or ""
        comp = plan.component
        ctx = self.context(component=comp)
        ctx.next_version = plan.next
        ctx.changelog = plan.changelog
        where = comp.dir(self.repo.path)
        files = VersionFiles(where, LAST_VERSION_FILE)
        message = f"chore(release): {comp.label(plan.next)}"
        left = self.repo.remote_branch_exists(branch)
        had_changelog = (where / CHANGELOG_FILE).exists()
        self.repo.run(["checkout", "-q", "-B", branch])

        try:
            files.write(plan.next)
            changelog.prepend(where / CHANGELOG_FILE, plan.changelog)
            synced = files.sync(plan.next)
            touched = touched_files(
                where.relative_to(self.repo.path),
                (LAST_VERSION_FILE, CHANGELOG_FILE, *synced),
            )

            if left:
                self._continue(plan, branch, touched)
            else:
                self.repo.add(touched)
                self.repo.commit(message)
                self.repo.push_upstream(branch)
        except (subprocess.CalledProcessError, OSError, ReleaseError) as e:
            self.repo.reset_hard()

            if not had_changelog:
                (where / CHANGELOG_FILE).unlink(missing_ok=True)

            self.repo.checkout(plan.base)
            self.repo.attempt(["branch", "-D", branch])

            if isinstance(e, ReleaseError):
                raise

            raise ReleaseError(
                f"could not push {branch}, nothing was published: {_stderr(e) or e}"
            ) from e

        opened = self._opened(left, branch, plan.base)

        if opened is None:
            logger.info("opening the release pull request %s → %s", branch, plan.base)
            opened = source.open_pr(
                ctx, base=plan.base, head=branch, title=message, body=plan.presented
            )

        ctx.pull_request = opened.url
        merged = landing.land(opened.number)
        self.repo.fetch(tags=False)
        self.repo.run(["tag", "-a", plan.tag, "-m", plan.tag, merged])
        self.repo.push_tag(plan.tag)
        self._publish(ctx, plan)
        self.repo.attempt(["checkout", "-q", plan.base])
        self.repo.attempt(["merge", "--ff-only", "--quiet", f"origin/{plan.base}"])
        self.repo.attempt(["branch", "-D", branch])
        left_behind = landing.drop(branch)

        if left_behind:
            ctx.warnings.append(left_behind)

        return ctx

    def release(
        self,
        level: str,
        dry_run: bool = False,
        prerelease: bool | None = None,
        component: str | None = None,
        name: str | None = None,
        notes: str | None = None,
        latest: bool = True,
        describe: Callable[[ReleasePlan], str | None] | None = None,
    ) -> Context:
        """`name` titles the release on the host; `notes` (Markdown) go above the generated commit list, in CHANGELOG.md and on the host; `latest=False` publishes without marking it the latest. `describe` writes the body the release pull request and the host release show instead of the changelog, called only when the release is applied; None keeps the changelog."""
        plan = self.plan(level, prerelease=prerelease, component=component)
        plan.name = name or None
        plan.latest = latest

        if notes and notes.strip():
            plan.changelog = with_notes(plan.changelog, notes.strip())
        logger.info(
            "bump %s%s -> %s%s",
            f"{plan.component.name} " if plan.component.name else "",
            plan.current,
            plan.next,
            " (pre-release)" if plan.prerelease else "",
        )

        if dry_run:
            logger.info("dry-run enabled, skipping writes")
            ctx = self.context(dry_run=True, component=plan.component)
            ctx.next_version = plan.next
            ctx.changelog = plan.changelog
            ctx.steps = plan.steps

            if plan.since and not plan.commits:
                ctx.warnings.append(no_commits(plan.since, plan.tag))

            self._warn_unreadable_rules(plan, ctx)

            return ctx

        if describe is not None:
            plan.body = describe(plan)

        ctx = self.apply(plan)
        ctx.steps = plan.steps

        return ctx

    def _warn_unreadable_rules(self, plan: ReleasePlan, ctx: Context) -> None:
        source = self.config.source_host

        if source is None or not plan.through:
            return

        try:
            warning = Landing(source, self.config.merge_methods).unreadable(plan.base)
        except ActionPlatformError:
            return

        if warning:
            ctx.warnings.append(warning)

    def current_version(self, component: Component) -> str:
        """What LAST_VERSION says — unless the repository has never been tagged for this component, in which case it is 0.0.0 whatever the file says."""
        if not self.repo.has_tag(component.tag_glob):
            return "0.0.0"

        return VersionFiles(component.dir(self.repo.path), LAST_VERSION_FILE).read()

    def next_version(
        self,
        level: str,
        prerelease: bool | None = None,
        component: str | None = None,
        branch: str | None = None,
    ) -> str:
        """The version a release would produce, without checking the tree or the tags — for previews."""
        comp = resolve(self.config.components, component)

        if prerelease is None:
            prerelease = (branch or self.repo.branch) not in STABLE_BRANCHES

        return self._next(self.current_version(comp), level, prerelease, comp)

    def _next(
        self, current: str, level: str, prerelease: bool, component: Component
    ) -> str:
        """The `[release] strategy` decides — semver unless platform.toml or a plugin says otherwise; it sees the versions already tagged for the component."""
        prefix = component.tag_prefix[:-1]
        taken = [t[len(prefix) :] for t in self.repo.tags() if t.startswith(prefix)]

        return self.config.release_strategy.next(current, level, prerelease, taken)

    def _undo_writes(
        self, touched: list[str], had_changelog: bool, where: Path
    ) -> None:
        self.repo.run(["reset", "-q", "--", *touched])
        tracked = [
            f for f in touched if had_changelog or not f.endswith(CHANGELOG_FILE)
        ]

        if tracked:
            self.repo.run(["checkout", "--", *tracked])

        if not had_changelog:
            (where / CHANGELOG_FILE).unlink(missing_ok=True)


def no_commits(since: str, tag: str) -> str:
    """The warning for a release with nothing in it, and what to do instead."""
    return (
        f"no commits since the last tag {since}, so {tag} would have an empty changelog; "
        f"deploy {since} to a test scope instead"
    )


def touched_files(rel: PurePath, names: Iterable[str]) -> list[str]:
    """Repository-relative names for `git add`, always with forward slashes."""
    return [(rel / name).as_posix() for name in names]


def with_notes(entry: str, notes: str) -> str:
    """The release notes under the entry's heading, the generated commit list below them."""
    lines = entry.split("\n")
    head = next((i for i, line in enumerate(lines) if line.startswith("#")), None)

    if head is None:
        return notes + "\n\n" + entry

    return "\n".join([*lines[: head + 1], "", notes, *lines[head + 1 :]])


def build_context(
    config: Config,
    repo_root: Path,
    dry_run: bool = False,
    stage: str | None = None,
    component: Component | None = None,
) -> Context:
    return wired.releaser(config, repo_root).context(
        dry_run=dry_run, stage=stage, component=component
    )


def release(
    config: Config,
    level: str,
    repo_root: Path,
    dry_run: bool = False,
    prerelease: bool | None = None,
    component: str | None = None,
) -> Context:
    return wired.releaser(config, repo_root).release(
        level, dry_run=dry_run, prerelease=prerelease, component=component
    )


def _shown(result: subprocess.CompletedProcess) -> str | None:
    return result.stdout if result.returncode == 0 else None


def _stderr(e: Exception) -> str:
    return getattr(e, "stderr", "") or ""
