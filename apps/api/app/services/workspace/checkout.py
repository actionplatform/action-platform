"""An app's repository checked out for one operation: cloned from the remote into a temporary folder, on the branch the app is on, with its pending edits written on top, and deleted when the operation ends.

Nothing is kept on disk between operations: the remote and the database hold
everything, so any API instance or worker serves any app from an empty disk.
"""

import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from functools import partial
from pathlib import Path

from action_platform.core.exception import ActionPlatformError
from action_platform.core.files import CONFIG_FILE
from action_platform.core.flow.local.git import (
    UnsafeUrl,
    check_remote_url,
    credential_scope_problem,
)
from action_platform.core.flow.local.repo.runner import subprocess_git
from action_platform.core.flow.local.repository import Repository
from action_platform.core.scaffold.installer import InstallError, install
from action_platform.runtime.observability import report
from app.core.errors import CloneFailed, CloneTimeout, Conflict, Gone, Upstream
from app.core.shared.urls import GitUrl
from app.repositories.workspace.drafts import StaleDraft
from app.repositories.workspace.registry import (
    Entry,
    MissingManifest,
    Registry,
    check_workspace,
    name_from_url,
)
from app.services.workspace.git_auth import for_entry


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


class Workspaces:
    def __init__(self, registry: Registry) -> None:
        self.registry = registry

    def adopt(
        self, url: str, name: str | None = None, require_manifest: bool = True
    ) -> Entry:
        """Bring a repository in: validate the url, check a temporary clone of it, register the entry. An already registered url answers its entry."""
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

        with _probed(url) as repo:
            check_workspace(repo.path)

            if require_manifest and not (repo.path / CONFIG_FILE).exists():
                raise MissingManifest(
                    f"{CONFIG_FILE} not found in {url} — install the platform on it first"
                )

            branch = repo.branch

        return self.registry.register(
            Entry(
                id=self.registry.new_id(),
                name=name or name_from_url(url),
                url=url,
                default_branch=branch,
            )
        )

    @contextmanager
    def scratch(
        self,
        id: str,
        ensure: bool = True,
        drafts: bool = True,
        timeout: float | None = None,
    ) -> Iterator[tuple[Entry, Path]]:
        """The app's repository on the branch it is on, with its pending edits written on top unless `drafts` is False, in a temporary folder deleted when the block ends; `ensure` puts back the platform files a branch lacks."""
        entry = self.registry.get(id)

        if not entry.url:
            raise Gone(f"{entry.name} has no remote to clone from")

        with (
            for_entry(entry.id),
            _cloned(
                entry.url, upstream=f"clone of {entry.name} failed", timeout=timeout
            ) as repo,
        ):
            self._on_branch(repo, entry)
            check_workspace(repo.path)
            installed = self.ensure_platform(entry, repo.path) if ensure else []

            if drafts and self.registry.drafts is not None:
                try:
                    self.registry.drafts.overlay(id, repo.path)
                except StaleDraft as e:
                    raise Conflict(
                        f"the pending changes to {', '.join(e.paths)} conflict with commits made on "
                        f"{repo.branch} since they were written: discard them (Discard changes on the app's Settings › Deploy) and apply the change again"
                    ) from e

                if installed:
                    self.registry.drafts.capture(id, repo.path)

            yield entry, repo.path

    def _on_branch(self, repo: Repository, entry: Entry) -> None:
        """Check out the branch the app is on; one gone from the remote falls back to its default branch, which the entry then records."""
        branch = entry.checked_out

        if not repo.tracking_branch_exists(branch):
            fallback = self.remote_default(repo, entry.default_branch)

            if not fallback:
                raise Gone(
                    f"branch {branch} no longer exists on the remote of {entry.name}"
                )

            if fallback != branch:
                entry.default_branch = fallback
                entry.branch = ""
                self.registry.register(entry)
                branch = fallback

        if repo.branch != branch:
            repo.run(["checkout", "-q", "-B", branch, f"origin/{branch}"])
            repo.run(["branch", "-q", f"--set-upstream-to=origin/{branch}", branch])

    @staticmethod
    def remote_default(repo: Repository, known: str) -> str:
        """The branch the remote points HEAD at, else the first of the known default, main and master that exists there."""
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
        """A branch without `platform.toml` (from before the platform) gets the platform files back, uncommitted, so the app never shows an error for something the platform can fix itself."""
        if (root / CONFIG_FILE).exists() or not (root / ".git").exists():
            return []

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


ADOPT_CLONE_TIMEOUT = 120.0
INSTALL_CLONE_TIMEOUT = 600.0


@contextmanager
def _probed(url: str) -> Iterator[Repository]:
    """The tip of `url`'s default branch, shallow and without blobs, in a temporary folder deleted when the block ends; a clone that runs past `ADOPT_CLONE_TIMEOUT` or fails unexpectedly is reported and refused with a code."""
    folder = Path(tempfile.mkdtemp(prefix="ap-workspace-"))
    runner = partial(subprocess_git, timeout=ADOPT_CLONE_TIMEOUT)

    try:
        try:
            repo = Repository.clone(
                url, folder / "repo", depth=1, blobless=True, runner=runner
            )
        except subprocess.CalledProcessError as e:
            raise ActionPlatformError(clone_problem(url, e.stderr or "")) from e
        except subprocess.TimeoutExpired as e:
            report(e)

            raise CloneTimeout(
                f"cloning {url} took longer than {int(ADOPT_CLONE_TIMEOUT)}s"
            ) from e
        except OSError as e:
            report(e)

            raise CloneFailed(f"cloning {url} failed: {e}") from e

        yield repo
    finally:
        shutil.rmtree(folder, ignore_errors=True)


@contextmanager
def _cloned(
    url: str, upstream: str | None = None, timeout: float | None = None
) -> Iterator[Repository]:
    """`url` cloned without its blobs into a temporary folder, deleted when the block ends; a refused clone says what to fix, as `Upstream` when `upstream` prefixes it; one that runs past `timeout` or fails unexpectedly is reported and refused with a code."""
    folder = Path(tempfile.mkdtemp(prefix="ap-workspace-"))
    runner = partial(subprocess_git, timeout=timeout)

    try:
        try:
            repo = Repository.clone(url, folder / "repo", blobless=True, runner=runner)
        except subprocess.CalledProcessError as e:
            if upstream:
                raise Upstream(f"{upstream}: {(e.stderr or '').strip() or url}") from e

            raise ActionPlatformError(clone_problem(url, e.stderr or "")) from e
        except subprocess.TimeoutExpired as e:
            report(e)

            raise CloneTimeout(
                f"cloning {url} took longer than {int(e.timeout)}s"
            ) from e
        except OSError as e:
            report(e)

            raise CloneFailed(f"cloning {url} failed: {e}") from e

        yield repo
    finally:
        shutil.rmtree(folder, ignore_errors=True)
