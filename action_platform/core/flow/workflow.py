"""Git-flow applied to one repository: audit, branches, pull requests, hooks."""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from action_platform.abc.source_host import (
    FindsMergedPullRequests,
    SourceHost,
    UpdatesPullRequests,
)
from action_platform.core import extensions
from action_platform.core.config import Config
from action_platform.core.context import PRRef
from action_platform.core.exception import ActionPlatformError
from action_platform.core.files import CONFIG_FILE
from action_platform.core.flow import gitflow as rules, hooks
from action_platform.core.flow.local.repository import Repository
from action_platform.core.flow.sync import behind
from action_platform.core.release import changelog
from action_platform.core.wiring import Wiring, slot, wired

MAX_BUNDLE_BYTES = 1_400_000
WORKTREES_DIR = ".worktrees"


class BranchError(ActionPlatformError):
    """Cannot start the branch."""


class PullRequestError(ActionPlatformError):
    """Cannot open the pull request."""


class PushError(ActionPlatformError):
    """Cannot push the branch."""


@dataclass
class Branch:
    name: str
    base: str
    pushed: bool = False
    path: Path | None = None


@dataclass
class WorktreeRemoved:
    path: Path
    branch: str


@dataclass
class Pushed:
    branch: str
    commits: list[str]
    created: bool


@dataclass
class Proposal:
    head: str
    base: str
    title: str
    body: str
    commits: list[str]


@dataclass
class HooksReport:
    installed: bool
    directory: Path | None = None
    preserved: list[str] = field(default_factory=list)
    skipped: str | None = None

    def __bool__(self) -> bool:
        return self.installed


def branch_name(kind: str, code: str, slug: str | None = None) -> str:
    if kind not in rules.current().kinds:
        raise BranchError(
            f"unknown branch kind: {kind} (available: {', '.join(sorted(rules.current().kinds))})"
        )

    code = code.strip()

    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", code):
        raise BranchError(f"invalid code: {code!r} (letters, digits, . _ -)")

    name = f"{kind}/{code}"

    if slug:
        name += "-" + slugify(slug)

    return name


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


@slot("gitflow")
class GitFlow:
    wiring: Wiring | None = None

    def __init__(self, repo: Repository | Path) -> None:
        self.repo = repo if isinstance(repo, Repository) else Repository(repo)

    def default_branch(self) -> str:
        found = self.repo.default_branch()

        if found is None:
            raise BranchError("cannot find a default branch (main or master)")

        return found

    def has_develop(self) -> bool:
        return self.repo.remote_branch_exists("develop")

    def resolve_base(self, kind: str, name: str | None = None) -> str:
        """develop when it exists on origin, else the default branch; hotfix/support and the sync branch that brings the stable branch back to develop always the default."""
        default = self.default_branch()

        if kind in rules.current().main_based or (name and rules.is_sync(name)):
            return default

        return "develop" if self.has_develop() else default

    def audit(self, since: str | None = None) -> rules.Report:
        """The current branch and its commits: on a work branch since it left its base; on a protected branch only what came after the last tag and, once the platform is committed, after that commit."""
        branch = self.repo.branch
        report = rules.Report(branch=branch)
        problem = rules.check_branch(branch)

        if problem:
            report.problems.append(problem)

        base = None

        if since is None and branch in rules.current().protected:
            commits = self._commits_on_protected()
        else:
            base = since or self._merge_base(branch)
            commits = self.repo.commits_since(base) if base else []

        report.checked_commits = len(commits)

        for subject in commits:
            problem = rules.check_commit(subject)

            if problem:
                report.problems.append(problem)

        if base:
            for message in self.repo.messages_since(base):
                problem = rules.check_ai(message)

                if problem and problem not in report.problems:
                    report.problems.append(problem)

        report.stable, report.behind = self._behind()
        report.hooks = [str(fault) for fault in self.hook_faults()]

        return report

    def _behind(self) -> tuple[str | None, list[rules.Missing]]:
        """The stable branch and the commits of it that origin/develop lacks, from the last fetch; nothing without a develop branch."""
        if not self.repo.tracking_branch_exists("develop"):
            return None, []

        stable = next(
            (b for b in rules.STABLE if self.repo.tracking_branch_exists(b)), None
        )

        if stable is None:
            return None, []

        try:
            return stable, behind(self.repo, "origin/develop", f"origin/{stable}")
        except (subprocess.CalledProcessError, OSError):
            return stable, []

    def plan_branch(self, kind: str, code: str, slug: str | None = None) -> Branch:
        """Name and base a branch would get, without touching the repository."""
        return Branch(
            name=branch_name(kind, code, slug),
            base=self.resolve_base(kind),
            pushed=False,
        )

    def start(
        self,
        kind: str,
        code: str,
        slug: str | None = None,
        push: bool = True,
        from_ref: str | None = None,
        worktree: Path | bool | None = None,
    ) -> Branch:
        """Start a work branch: from the checked-out base by default, from `from_ref` (the base or origin/<base>) without touching the base, or in a new worktree at `worktree`, which is `<checkout>/.worktrees/<kind>-<code>` when True."""
        if not worktree and not self.repo.is_clean():
            raise BranchError("working tree is dirty — commit or stash first")

        name = branch_name(kind, code, slug)
        base = self.resolve_base(kind, name)
        target = self._worktree_target(worktree, kind, code)
        self.install_hooks()
        self.repo.fetch(tags=False)

        if self.repo.remote_branch_exists(name) or self.repo.local_branch_exists(name):
            raise BranchError(f"branch {name} already exists")

        start = self._start_ref(base, from_ref, target is not None)

        if start is None:
            self.repo.checkout(base)
            self.repo.run(["pull", "--ff-only", "--end-of-options", "origin", base])
            self.repo.checkout(name, create=True)
            home = self.repo
        elif target is None:
            self.repo.create_branch(name, start)
            home = self.repo
        else:
            self.repo.add_worktree(target, name, start)
            home = Repository(target, self.repo.runner)

        if push:
            home.push_upstream(name)

        return Branch(name=name, base=base, pushed=push, path=target)

    def _worktree_target(
        self, worktree: Path | bool | None, kind: str, code: str
    ) -> Path | None:
        if not worktree:
            return None

        target = (
            self._default_worktree(kind, code)
            if worktree is True
            else Path(worktree).expanduser().resolve()
        )

        if target.exists() and (not target.is_dir() or any(target.iterdir())):
            raise BranchError(f"worktree path {target} exists and is not empty")

        return target

    def _default_worktree(self, kind: str, code: str) -> Path:
        root = Repository(self.repo.checkout_root(), self.repo.runner)
        folder = root.path / WORKTREES_DIR
        target = folder / f"{kind}-{code}".replace("/", "-")

        if not root.is_ignored(target):
            raise BranchError(
                f"{folder} is not ignored by git: add {WORKTREES_DIR}/ to .gitignore "
                "or .git/info/exclude, or pass a worktree path"
            )

        return target

    def remove_worktree(self, path: Path) -> WorktreeRemoved:
        """Remove the worktree at `path` once its work is merged; refuses one with uncommitted changes and the main checkout."""
        target = Path(path).expanduser().resolve()

        if not target.is_dir():
            raise BranchError(f"worktree {target} does not exist")

        if target == self.repo.checkout_root():
            raise BranchError(f"{target} is the main checkout, not a worktree")

        name = Repository(target, self.repo.runner).branch
        self.repo.remove_worktree(target)

        return WorktreeRemoved(path=target, branch=name)

    def _start_ref(
        self, base: str, from_ref: str | None, in_worktree: bool
    ) -> str | None:
        if from_ref is None and not in_worktree:
            return None

        start = from_ref or f"origin/{base}"

        if start not in (base, f"origin/{base}"):
            raise BranchError(
                f"cannot start from {start}: this kind starts from {base} or origin/{base}"
            )

        if not self.repo.ref_exists(start):
            raise BranchError(f"ref {start} does not resolve")

        return start

    def propose(self, base: str | None = None, title: str | None = None) -> Proposal:
        """Everything a pull request needs, computed from the branch."""
        head = self.repo.branch

        if head in rules.current().protected and not rules.current().promotes(head):
            raise PullRequestError(
                f"'{head}' is a protected branch — start a branch first: action-platform branch feature <code>"
            )

        report = self.audit()

        if not report.ok:
            raise PullRequestError(
                "branch does not follow git-flow:\n  - "
                + "\n  - ".join(report.problems)
            )

        default = self.default_branch()
        has_develop = self.has_develop()
        allowed = rules.allowed_targets(head, default, has_develop)

        if base is None:
            if not allowed:
                raise PullRequestError(f"'{head}' has no merge target under git-flow")

            base = (
                default
                if default in allowed and head.startswith(("release/", "hotfix/"))
                else sorted(allowed)[0]
            )

        problem = rules.check_target(head, base, default, has_develop)

        if problem:
            raise PullRequestError(problem)

        commits = self.repo.commits_since(f"origin/{base}")

        if not commits:
            raise PullRequestError(f"no commits on {head} beyond origin/{base}")

        return Proposal(
            head=head,
            base=base,
            title=title or commits[-1],
            body=_body(commits),
            commits=commits,
        )

    def open_pr(
        self,
        base: str | None = None,
        title: str | None = None,
        body: str | None = None,
        draft: bool = False,
        config: Config | None = None,
    ) -> PRRef:
        config = config or Config.from_toml(self.repo.path / CONFIG_FILE)

        if config.source_host is None:
            raise PullRequestError(
                "platform.toml has no [source_host]; cannot open a pull request"
            )

        proposal = self.propose(base=base, title=title)

        for text, what in (
            (proposal.title, "pull request title"),
            (body, "pull request body"),
        ):
            problem = rules.check_ai(text or "", what)

            if problem:
                raise PullRequestError(problem)

        host = config.source_host
        self._refuse_merged(host, proposal)
        pushed = self._published(proposal.head)

        if isinstance(host, UpdatesPullRequests):
            existing = host.open_pull_request_for(
                host.repo, proposal.head, proposal.base
            )

            if existing is not None:
                if body is not None:
                    host.update_pull_request(host.repo, existing.number, body)

                return PRRef(
                    number=existing.number,
                    url=existing.url,
                    existing=True,
                    updated=body is not None,
                    pushed=len(pushed.commits),
                )

        ctx = (self.wiring or wired).releaser(config, self.repo).context()

        ref = host.open_pr(
            ctx,
            base=proposal.base,
            head=proposal.head,
            title=proposal.title,
            body=body or proposal.body,
            draft=draft,
        )
        ref.pushed = len(pushed.commits)
        extensions.current().after_pull_request(ref)

        return ref

    def _refuse_merged(self, host: SourceHost, proposal: Proposal) -> None:
        if not isinstance(host, FindsMergedPullRequests):
            return

        merged = host.merged_pull_request_for(
            host.repo, proposal.head, proposal.base, self.repo.head
        )

        if merged is not None:
            raise PullRequestError(
                f"'{proposal.head}' was already merged into {proposal.base} by pull request #{merged.number}: start a new branch for new work"
            )

    def commit(self, paths: list[str], message: str) -> None:
        """Commit exactly `paths` with `message` on the current work branch; a protected branch or a message that is not a Conventional Commit is refused before anything is staged."""
        self._work_branch()
        problem = rules.check_commit(message)

        if problem:
            raise PushError(problem)

        if not paths:
            raise PushError("name the files to commit")

        self.repo.add(paths)
        self.repo.commit(message)

    def push(self) -> Pushed:
        """Push the current branch after the git-flow audit passes: created upstream when origin lacks it, otherwise fast-forwarded with the commits origin does not have yet."""
        return self._push(self._audited())

    def bundle(self, path: Path) -> Pushed:
        """Write the current branch's commits that origin does not have to the git bundle at `path`, after the git-flow audit passes — what the platform pushes on the caller's behalf."""
        head = self._audited()
        self.repo.fetch(tags=False)
        tracking = f"origin/{head}"

        if self.repo.tracking_branch_exists(head):
            if not self.repo.is_ancestor(tracking, "HEAD"):
                raise PushError(
                    f"{tracking} has commits this checkout does not: pull or rebase onto it first; the platform never force-pushes"
                )

            commits = self.repo.commits_since(tracking)
            created = False
        else:
            base = self._merge_base(head)
            commits = self.repo.commits_since(base) if base else []
            created = True

        if not commits:
            raise PushError(f"origin already has every commit of {head}")

        self.repo.bundle(head, path)

        if path.stat().st_size > MAX_BUNDLE_BYTES:
            raise PushError(
                f"the commits of {head} take {path.stat().st_size // 1024} KB bundled, over the {MAX_BUNDLE_BYTES // 1024} KB the platform accepts"
            )

        return Pushed(branch=head, commits=commits, created=created)

    def _work_branch(self) -> str:
        head = self.repo.branch

        if head in rules.current().protected:
            raise PushError(
                f"'{head}' is a protected branch — start a branch first: action-platform branch feature <code>"
            )

        return head

    def _audited(self) -> str:
        head = self._work_branch()
        report = self.audit()

        if not report.ok:
            raise PushError(
                "branch does not follow git-flow:\n  - "
                + "\n  - ".join(report.problems)
            )

        return head

    def _published(self, head: str) -> Pushed:
        if head not in rules.current().protected:
            return self._push(head)

        if not self.repo.remote_branch_exists(head):
            raise PullRequestError(f"'{head}' is not on origin")

        return Pushed(branch=head, commits=[], created=False)

    def _push(self, head: str) -> Pushed:
        if not self.repo.remote_branch_exists(head):
            base = self._merge_base(head)
            commits = self.repo.commits_since(base) if base else []
            self.repo.push_upstream(head)

            return Pushed(branch=head, commits=commits, created=True)

        self.repo.fetch(tags=False)
        tracking = f"origin/{head}"

        if not self.repo.is_ancestor(tracking, "HEAD"):
            raise PushError(
                f"{tracking} has commits this checkout does not: pull or rebase onto it first; the platform never force-pushes"
            )

        commits = self.repo.commits_since(tracking)

        if commits:
            self.repo.push(f"HEAD:refs/heads/{head}")

        return Pushed(branch=head, commits=commits, created=False)

    def install_hooks(self) -> HooksReport:
        """Write the hook shims where git looks for them, keeping any hook the user already had: it is renamed to <name>.pre-action-platform and still runs after ours."""
        if not self.repo.exists():
            return HooksReport(installed=False)

        target, skipped = self._hooks_dir()

        if target is None:
            return HooksReport(installed=False, skipped=skipped)

        python = hooks.interpreter()

        if not os.access(python, os.X_OK):
            raise hooks.HooksError(
                f"cannot install the git hooks: the interpreter {python} is not executable"
            )

        target.mkdir(parents=True, exist_ok=True)
        report = HooksReport(installed=True, directory=target)

        for name in hooks.NAMES:
            dest = target / name

            if dest.exists() and hooks.MARK not in dest.read_text(
                errors="replace", encoding="utf-8"
            ):
                keep = target / f"{name}.pre-action-platform"

                if not keep.exists():
                    dest.replace(keep)
                    keep.chmod(0o755)
                    report.preserved.append(name)

            dest.write_text(hooks.shim(name), encoding="utf-8", newline="\n")
            dest.chmod(0o755)

        for name in hooks.LEGACY:
            legacy = target / name

            if legacy.is_file() and hooks.LEGACY_MARK in legacy.read_text(
                errors="replace", encoding="utf-8"
            ):
                legacy.unlink()

        broken = [f for f in hooks.inspect(target) if f.hook in hooks.NAMES]

        if broken:
            raise hooks.HooksError(
                "the git hooks were written but would fail:\n  - "
                + "\n  - ".join(str(f) for f in broken)
            )

        return report

    def hook_faults(self) -> list[hooks.Fault]:
        """The installed hooks that would fail when git runs them, in the directory git reads, versioned or not."""
        if not self.repo.exists():
            return []

        target, _ = self._hooks_location()

        return hooks.inspect(target) if target.is_dir() else []

    def _hooks_location(self) -> tuple[Path, str | None]:
        """The directory git reads hooks from and, when core.hooksPath names one, that setting."""
        custom = self.repo.attempt(["config", "--get", "core.hooksPath"]).stdout.strip()

        if not custom:
            return self.repo.common_dir() / "hooks", None

        path = (
            Path(custom)
            if Path(custom).is_absolute()
            else (self.repo.path / custom).resolve()
        )

        return path, custom

    def _hooks_dir(self) -> tuple[Path | None, str | None]:
        """Where git will look for hooks: core.hooksPath when set (Husky, lefthook…), else .git/hooks."""
        path, custom = self._hooks_location()

        if custom is None:
            return path, None

        try:
            tracked = (
                self.repo.attempt(["ls-files", "--error-unmatch", str(path)]).returncode
                == 0
            )
        except OSError:
            tracked = False

        if tracked:
            return (
                None,
                f"core.hooksPath points at {custom}, which is versioned in the repository; hooks left untouched",
            )

        return path, None

    def _merge_base(self, branch: str) -> str | None:
        if branch in rules.current().protected:
            return self.repo.latest_tag()

        for candidate in (
            "origin/develop",
            "develop",
            "origin/main",
            "main",
            "origin/master",
            "master",
        ):
            base = self.repo.merge_base(branch, candidate)

            if base:
                return base

        return None

    def _commits_on_protected(self) -> list[str]:
        tag = self.repo.latest_tag()
        installed = self.repo.first_commit_adding(CONFIG_FILE)

        if installed is None:
            return self.repo.commits_since(tag) if tag else []

        revisions = ["HEAD", f"^{installed}"]

        if tag:
            revisions.append(f"^{tag}")

        return self.repo.subjects(*revisions, ancestry_path=installed)


def _body(commits: list[str]) -> str:
    rendered = changelog.render("next", commits)
    lines = rendered.splitlines()[2:]

    return "\n".join(lines).strip() or "\n".join(f"- {c}" for c in commits)
