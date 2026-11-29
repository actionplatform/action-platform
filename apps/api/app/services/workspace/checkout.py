"""A disposable clone per app: rebuilt from the remote when missing, brought level with it before every use, with the app's pending edits written on top.

Nothing survives here that is not on the remote or in the database, so any
API instance or worker can serve any app from an empty disk.
"""

import shutil
import subprocess
import tempfile
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from action_platform.core.exception import ActionPlatformError
from action_platform.core.files import CONFIG_FILE
from action_platform.core.flow.local.git import (
    UnsafeUrl,
    check_ref,
    check_remote_url,
    credential_scope_problem,
)
from action_platform.core.flow.local.repository import (
    Repository,
    SyncError,
    _fetch_problem,
)
from action_platform.core.scaffold.installer import InstallError, install
from action_platform.runtime.settings import settings
from app.core.errors import Gone, Upstream
from app.core.shared.urls import GitUrl
from app.repositories.workspace.registry import (
    Entry,
    MissingManifest,
    Registry,
    UnsafeWorkspace,
    check_workspace,
    name_from_url,
)


def clone_problem(url: str, stderr: str) -> str:
    """Why a clone failed, in terms of what to fix: a refused credential names where access is granted, an unknown repository says it may only be hidden."""
    text = stderr.strip()
    repo = GitUrl(url).repo or url
    kind = GitUrl(url).kind

    if (
        "403" in text
        or "access to repository not granted" in text.lower()
        or "Authentication failed" in text
        or "could not read Username" in text
    ):
        scope = credential_scope_problem(url)

        if scope:
            return f"cannot read {repo}: {scope}"

        where = (
            "If it is a private repository of an organization, the organization may restrict third-party OAuth apps "
            "(an owner approves the app under the organization's Settings → Third-party access), "
            "or the GitHub App is not installed there with access to this repository; "
            "otherwise reconnect the host in Settings with a token that can read private repositories."
            if kind == "github"
            else "Reconnect the host in Settings with an account that can read it."
        )

        return (
            f"cannot read {repo}: the code host refused the connected account. {where}"
        )

    if "not found" in text.lower() or "does not appear to be a git repository" in text:
        return f"cannot read {repo}: it does not exist, or the connected account cannot see it"

    if "Could not resolve host" in text or "unable to access" in text:
        return f"cannot read {repo}: the code host could not be reached"

    return f"clone failed: {text.splitlines()[-1] if text else url}"


class Clones:
    """Per-process bookkeeping of the clones on disk: one lock per app, and when each was last leveled with its remote."""

    def __init__(self) -> None:
        self.locks: dict[str, threading.Lock] = {}
        self.guard = threading.Lock()
        self.fresh: dict[str, float] = {}

    def lock(self, id: str) -> threading.Lock:
        with self.guard:
            return self.locks.setdefault(id, threading.Lock())

    def leveled(self, id: str) -> None:
        self.fresh[id] = time.monotonic()

    def stale(self, id: str, ttl: float) -> bool:
        return time.monotonic() - self.fresh.get(id, 0) > ttl

    def forget(self, id: str) -> None:
        with self.guard:
            self.locks.pop(id, None)
            self.fresh.pop(id, None)


CLONES = Clones()


class Workspaces:
    def __init__(self, registry: Registry, ttl: float | None = None) -> None:
        self.registry = registry
        self.ttl = settings.workspaces.ttl if ttl is None else ttl
        self.clones = CLONES

    def adopt(
        self, url: str, name: str | None = None, require_manifest: bool = True
    ) -> Entry:
        """Bring a repository in: validate the url, clone it into a workspace, check the clone, register the entry. An already registered url answers its entry."""
        url = url.strip()

        if not url or any(c.isspace() for c in url):
            raise ActionPlatformError(f"not a git url: {url}")

        try:
            check_remote_url(url)
        except UnsafeUrl as e:
            raise ActionPlatformError(str(e)) from e

        known = self.registry.by_url(url)

        if known is not None:
            return known

        id = self.registry.new_id()
        path = self.registry.workspaces / id
        path.parent.mkdir(parents=True, exist_ok=True)

        try:
            repo = Repository.clone(url, path)
        except subprocess.CalledProcessError as e:
            raise ActionPlatformError(clone_problem(url, e.stderr or "")) from e

        try:
            check_workspace(path)
        except UnsafeWorkspace:
            shutil.rmtree(path, ignore_errors=True)
            raise

        if require_manifest and not (path / CONFIG_FILE).exists():
            shutil.rmtree(path, ignore_errors=True)

            raise MissingManifest(
                f"{CONFIG_FILE} not found in {url} — install the platform on it first"
            )

        return self.registry.register(
            Entry(
                id=id,
                name=name or name_from_url(url),
                url=url,
                path=str(path),
                default_branch=repo.branch,
            )
        )

    def checkout(self, id: str, fresh: bool = False) -> tuple[Entry, Path]:
        """The app's clone on the branch it is checked out on, level with the remote, drafts applied."""
        entry = self.registry.get(id)
        root = Path(entry.path)

        with self.clones.lock(id):
            if not root.is_dir():
                self._clone(entry, root)
                self.clones.forget(id)

            repo = Repository(root)
            leveled = fresh or self.clones.stale(id, self.ttl)

            if leveled:
                self._level(repo, entry)
                self.clones.leveled(id)

            installed = self.ensure_platform(entry, root)

            if self.registry.drafts is not None:
                drafted = self.registry.drafts.overlay(id, root)

                if installed or (leveled and drafted):
                    self.registry.drafts.capture(id, root)

        return entry, root

    @contextmanager
    def at_tag(self, id: str, version: str) -> Iterator[tuple[str, Path]]:
        """The release `version` names, fetched from the remote and checked out detached into a temporary worktree of the app's clone; gone when the block ends, the clone untouched."""
        entry, root = self.checkout(id, fresh=True)
        repo = Repository(root)
        found = ""

        with self.clones.lock(id):
            for name in dict.fromkeys(
                check_ref(n) for n in (version, f"v{version.lstrip('v')}")
            ):
                repo.attempt(
                    [
                        "fetch",
                        "--quiet",
                        "origin",
                        f"+refs/tags/{name}:refs/tags/{name}",
                    ]
                )

                if repo.ref_exists(f"refs/tags/{name}"):
                    found = name
                    break

            if not found:
                raise Gone(f"{entry.name} has no release {version} on its remote")

            tree = Path(tempfile.mkdtemp(prefix="ap-release-"))
            repo.run(
                [
                    "worktree",
                    "add",
                    "--quiet",
                    "--detach",
                    str(tree),
                    f"refs/tags/{found}",
                ]
            )

        try:
            yield found, tree
        finally:
            with self.clones.lock(id):
                repo.attempt(["worktree", "remove", "--force", str(tree)])
                repo.attempt(["worktree", "prune"])

            shutil.rmtree(tree, ignore_errors=True)

    def clone_missing(self, entry: Entry) -> Path:
        """The clone of `entry`, made when this process has none, neither levelled nor installed on."""
        root = Path(entry.path)

        with self.clones.lock(entry.id):
            if not root.is_dir():
                self._clone(entry, root)
                self.clones.forget(entry.id)

        return root

    def refresh(self, id: str) -> tuple[Entry, Path]:
        return self.checkout(id, fresh=True)

    def drop(self, id: str, root: Path) -> None:
        self.clones.forget(id)

        if not root.is_symlink() and root.resolve().is_relative_to(
            self.registry.workspaces.resolve()
        ):
            shutil.rmtree(root, ignore_errors=True)

    def _clone(self, entry: Entry, root: Path) -> None:
        if not entry.url:
            raise Gone(f"{entry.name} has no remote to clone from")

        root.parent.mkdir(parents=True, exist_ok=True)

        try:
            Repository.clone(entry.url, root)
        except subprocess.CalledProcessError as e:
            shutil.rmtree(root, ignore_errors=True)

            raise Upstream(
                f"clone of {entry.name} failed: {(e.stderr or '').strip() or entry.url}",
            ) from e

        try:
            check_workspace(root)
        except UnsafeWorkspace:
            shutil.rmtree(root, ignore_errors=True)
            raise

    def _level(self, repo: Repository, entry: Entry) -> None:
        """Discard whatever the clone has and match the remote branch the app is on; the draft is the only local state, and it is written back afterwards."""
        branch = entry.checked_out

        try:
            repo.run(["fetch", "--quiet", "--prune", "--force", "--tags", "origin"])
        except subprocess.CalledProcessError as e:
            raise SyncError(_fetch_problem(e.stderr or "")) from e

        repo.reset_hard()
        repo.clean()

        if not repo.tracking_branch_exists(branch):
            fallback = self.remote_default(repo, entry.default_branch)

            if fallback and fallback != branch:
                entry.default_branch = fallback
                entry.branch = ""
                self.registry.register(entry)
                branch = fallback

        if repo.tracking_branch_exists(branch):
            repo.run(["checkout", "-q", "-B", branch, f"origin/{branch}"])
            repo.run(["branch", "-q", f"--set-upstream-to=origin/{branch}", branch])
        elif repo.local_branch_exists(branch):
            repo.run(["checkout", "-q", branch])
        else:
            raise SyncError(
                f"branch {branch} no longer exists on the remote of {entry.name}"
            )

        check_workspace(Path(repo.path))

    @staticmethod
    def remote_default(repo: Repository, known: str) -> str:
        """The branch the remote points HEAD at, else the first of the known default, main and master that exists there."""
        repo.attempt(["remote", "set-head", "origin", "--auto"])
        head = repo.attempt(
            ["symbolic-ref", "-q", "refs/remotes/origin/HEAD"]
        ).stdout.strip()
        pointed = (
            head.removeprefix("refs/remotes/origin/")
            if head.startswith("refs/remotes/origin/")
            else ""
        )

        for candidate in (pointed, known, "main", "master"):
            if candidate and repo.tracking_branch_exists(candidate):
                return candidate

        return ""

    @staticmethod
    def ensure_platform(entry: Entry, root: Path) -> list[str]:
        """A clone that lost `platform.toml` (a branch from before the platform) gets it back, uncommitted — the manifest of the default branch when the repository has one, else a fresh install — so the app never shows an error for something the platform can fix itself."""
        if (root / CONFIG_FILE).exists() or not (root / ".git").exists():
            return []

        shown = Repository(root).attempt(
            ["show", f"origin/{entry.default_branch}:{CONFIG_FILE}"]
        )

        if shown.returncode == 0 and shown.stdout.strip():
            (root / CONFIG_FILE).write_text(shown.stdout, encoding="utf-8")

            return [CONFIG_FILE]

        try:
            plan = install(root, type_="web", name=entry.name)
        except InstallError:
            try:
                plan = install(root, type_="web", language="none", name=entry.name)
            except InstallError:
                plan = install(
                    root, type_="web", language="none", ci="none", name=entry.name
                )

        return plan.created
