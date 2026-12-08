"""A checkout linked to the hosted platform the CLI is logged in to: its git remote is an app there. A linked checkout's deploys, rollbacks, releases and tear-downs run on the platform, which applies its permissions, freezes and approval policies; nothing of them runs on this machine."""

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
    Diagnosis,
    JobQueued,
    ReadinessRow,
    ReleasePreview,
    ScopeTornDown,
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
        skip_gates: tuple[str, ...] = (),
    ) -> list[DeployResult] | JobQueued:
        with self._handed("deploy"):
            return self.remote.deploy(
                self.app.id,
                stage,
                dry_run,
                version,
                target=target,
                reason=reason,
                skip_gates=skip_gates,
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

    def destroy(
        self, target: str | None, stage: str | None
    ) -> ScopeTornDown | JobQueued:
        """What `stage` runs torn down by the platform (since 0.68.0): every deploy target serving it, or `target`."""
        self.names_scope(stage)

        with self._handed("destroy"):
            project, app = self._ref()

            return self.remote.destroy_scope(project, app, stage, target)

    def diagnose(self, stage: str | None) -> list[Diagnosis]:
        """Health, status and URL of what the app runs, as the platform sees it."""
        with self._handed("diagnose"):
            return self.remote.diagnose(self.app.id, stage)

    def readiness(self, version: str, stage: str | None) -> list[ReadinessRow]:
        """The readiness the platform recorded for release `version`: one row per scope, or the row of `stage`."""
        with self._handed("readiness"):
            project, app = self._ref()
            rows = self.remote.readiness(project, app, normalize_tag(version))

        return [row for row in rows if stage is None or row.stage == stage]

    def names_scope(self, stage: str | None) -> None:
        """A tear-down on the platform names its scope: there is no default there."""
        if not stage:
            raise ActionPlatformError(
                f"{self.app.name} is an app on {self.server}: name the scope to "
                "tear down (--scope); nothing ran on this machine"
            )

    def _previous(self, target: str | None, stage: str | None) -> str:
        if not target or not stage:
            raise ActionPlatformError(
                f"{self.app.name} is an app on {self.server}: name the version to "
                "return to, or the target and the scope to return to the previous one"
            )

        project, app = self._ref()

        return previous_release(
            self.remote.deployments(project, app).deployments, target, stage
        )

    def _ref(self) -> tuple[str, str]:
        """The ids of the app's project and of the app in it."""
        for project in self.remote.projects():
            for ref in project.apps:
                if ref.registry_id == self.app.id:
                    return project.id, ref.id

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
    """The link of the checkout at `root`, or None when the CLI is not logged in or its git remote is no app in any organization the login's user belongs to. Logged in, a platform that cannot say which apps it has refuses: the checkout may be one of them. An app of the user's organizations that the token does not reach refuses too (since 0.67.0): running it here would skip the platform's permissions, freezes and approvals."""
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
            f"an app there ({e}): deploy, rollback, release and destroy go through "
            "it, so nothing ran on this machine"
        ) from e

    match = next((a for a in apps if repo_key(a.url) == key), None)

    if match is not None:
        return Link(remote, match, repo.branch)

    _unreached(remote, key)

    return None


def _unreached(remote: Remote, key: str) -> None:
    """Refuse when `key` is an app of the user's organizations the token does not reach, or when the platform cannot say."""
    try:
        known = remote.knows_repository(key)
    except ActionPlatformError as e:
        raise ActionPlatformError(
            f"logged in to {remote.server}, which cannot say whether {key} is an app "
            f"in one of your organizations there ({e}): deploy, rollback, release and "
            "destroy go through it, so nothing ran on this machine"
        ) from e

    if known:
        raise ActionPlatformError(
            f"{key} is an app in one of your organizations on {remote.server}, but "
            "the token this login holds does not reach it: log in again with a token "
            f"that does (`action-platform login {remote.server}`) to run it there; "
            "nothing ran on this machine"
        )


def app_link(ref: str) -> Link:
    """The app `ref` (its id or name) on the platform the CLI is logged in to, whatever the working directory."""
    creds = load()

    if creds is None:
        raise ActionPlatformError(
            f"not logged in: `action-platform login <server>` to reach app {ref!r}"
        )

    remote = Remote(creds.server, creds.token)

    try:
        apps = remote.apps()
        projects = remote.projects()
    except ActionPlatformError as e:
        raise ActionPlatformError(
            f"{remote.server} cannot list its apps ({e}): nothing ran on this machine"
        ) from e

    pairs = [(project, app) for project in projects for app in project.apps]
    found = [(p, a) for p, a in pairs if ref in (a.registry_id, a.id)] or [
        (p, a) for p, a in pairs if a.name == ref
    ]

    if len(found) > 1:
        options = ", ".join(f"{a.registry_id} ({p.name})" for p, a in found)

        raise ActionPlatformError(
            f"{len(found)} apps are named {ref!r} on {remote.server}: pass one id: {options}"
        )

    match = next((a for a in apps if found and a.id == found[0][1].registry_id), None)

    if match is None:
        raise ActionPlatformError(
            f"no app {ref!r} on {remote.server}: pass its id or name as the platform lists it"
        )

    return Link(remote, match, match.branch or "")


def resolve(root: Path, app: str | None) -> Link | None:
    """The app named by `app` when given, else the link of the checkout at `root`."""
    return app_link(app) if app else linked(root)


def without_app(root: Path) -> str:
    """Why a run at `root` has no platform app in context, and how to name one."""
    return (
        f"no platform app is in context at {root} (not a checkout of an app on the "
        "platform the CLI is logged in to), so this ran on this machine without the "
        "CI servers connected there: pass the app with --app <id or name>"
    )
