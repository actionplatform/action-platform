"""A checkout linked to the hosted platform the CLI is logged in to: its git remote is an app there. A linked checkout's deploys, rollbacks and releases run on the platform, which applies its freezes and approval policies; nothing of them runs on this machine."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow.local.repository import Repository
from action_platform.core.release.tags import normalize_tag
from action_platform.remote.client import Remote, RemoteError
from action_platform.remote.credentials import load
from action_platform.remote.schemas import (
    AppRow,
    DeploymentRow,
    DeployResult,
    JobQueued,
    ReleasePreview,
)

SHIPPED = ("verified", "success")


def repo_key(url: str) -> str:
    """owner/name of a git URL, so https://github.com/a/b.git and git@github.com:a/b match."""
    text = url.strip().removesuffix(".git").rstrip("/")
    text = text.replace(":", "/")
    parts = [p for p in text.split("/") if p]

    return "/".join(parts[-2:]).lower() if len(parts) >= 2 else ""


def _when(row: DeploymentRow) -> str:
    return row.finished_at or row.started_at or row.synced_at or ""


def previous_release(rows: list[DeploymentRow], target: str, stage: str) -> str:
    """The tag of the newest release `target` ran successfully in `stage` before the one it runs now."""
    shipped = sorted(
        (
            r
            for r in rows
            if r.target == target and r.stage == stage and r.status in SHIPPED
        ),
        key=_when,
        reverse=True,
    )

    if not shipped:
        raise ActionPlatformError(
            f"no successful deployment of {target} in {stage} is recorded: nothing to roll back from"
        )

    earlier = next((r for r in shipped if r.version != shipped[0].version), None)

    if earlier is None:
        raise ActionPlatformError(
            f"{target} in {stage} runs {shipped[0].version} and no earlier successful release is recorded: pass `version`"
        )

    return normalize_tag(earlier.version)


@dataclass(frozen=True)
class Link:
    remote: Remote
    app: AppRow
    branch: str

    @property
    def server(self) -> str:
        return self.remote.server

    def deploy(
        self,
        stage: str | None,
        dry_run: bool,
        version: str | None,
        target: str | None = None,
        reason: str | None = None,
    ) -> list[DeployResult] | JobQueued:
        with self._handed("deploy"):
            return self.remote.deploy(
                self.app.id, stage, dry_run, version, target=target, reason=reason
            )

    def rollback(
        self,
        version: str | None,
        target: str | None,
        stage: str | None,
        dry_run: bool = False,
        reason: str | None = None,
    ) -> list[DeployResult] | JobQueued:
        """A deploy of an earlier release; without `version`, the one `target` ran in `stage` before the current one."""
        with self._handed("rollback"):
            tag = normalize_tag(version) if version else self._previous(target, stage)

            return self.remote.deploy(
                self.app.id, stage, dry_run, tag, target=target, reason=reason
            )

    def release(
        self, level: str, dry_run: bool, component: str | None = None
    ) -> ReleasePreview | JobQueued:
        with self._handed("release"):
            return self.remote.release(
                self.app.id, level, dry_run, self.branch, component
            )

    def _previous(self, target: str | None, stage: str | None) -> str:
        if not target or not stage:
            raise ActionPlatformError(
                f"{self.app.name} is an app on {self.server}: name the version to "
                "return to, or the target and the scope to return to the previous one"
            )

        for project in self.remote.projects():
            for ref in project.apps:
                if ref.registry_id == self.app.id:
                    rows = self.remote.deployments(project.id, ref.id).deployments

                    return previous_release(rows, target, stage)

        raise ActionPlatformError(f"{self.app.name} has no project on {self.server}")

    @contextmanager
    def _handed(self, action: str) -> Iterator[None]:
        try:
            yield
        except RemoteError as e:
            if e.status >= 500:
                raise ActionPlatformError(
                    f"{self.server} failed the {action} ({e.status}: {e.detail}); nothing ran on this machine"
                ) from e

            code = f" ({e.code})" if e.code and e.code != e.detail else ""

            raise ActionPlatformError(
                f"{self.server} refused the {action}{code}: {e.detail}"
            ) from e


def linked(root: Path) -> Link | None:
    """The link of the checkout at `root`, or None when the CLI is not logged in or its git remote is no app on the platform. Logged in, a platform that cannot say which apps it has refuses: the checkout may be one of them."""
    creds = load()

    if creds is None:
        return None

    top = next((p for p in (root, *root.parents) if (p / ".git").exists()), None)

    if top is None:
        return None

    repo = Repository(top)
    key = repo_key(repo.remote_url())

    if not key:
        return None

    remote = Remote(creds.server, creds.token)

    try:
        apps = remote.apps()
    except ActionPlatformError as e:
        raise ActionPlatformError(
            f"logged in to {remote.server}, which cannot say whether this checkout is "
            f"an app there ({e}): deploy, rollback and release go through it, so "
            "nothing ran on this machine"
        ) from e

    match = next((a for a in apps if repo_key(a.url) == key), None)

    return Link(remote, match, repo.branch) if match else None
