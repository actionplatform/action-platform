"""How a generated project reaches its source host: git init, hooks, first commit, remote repository, push."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Protocol, cast

from action_platform.abc.source_host import SourceHost, SupportsRepoCreation
from action_platform.core import wiring
from action_platform.core.config import Config
from action_platform.core.exception import TemplateError
from action_platform.core.files import CONFIG_FILE
from action_platform.core.flow.local.repository import Repository
from action_platform.core.manifest import Manifest
from action_platform.core.wiring import wired

SHEBANG = b"#!"
NOT_A_SHEBANG = b"#!["


def executable_files(project: Path, modes: dict[str, str]) -> list[str]:
    """The tracked regular files that must be executable but are not in the index: those with an executable bit on disk, or starting with a shebang, which holds where the file system has no modes."""
    found = []

    for name, mode in modes.items():
        if mode != "100644":
            continue

        path = project / name

        try:
            with path.open("rb") as handle:
                head = handle.read(3)
            on_disk = path.stat().st_mode & 0o111
        except OSError:
            continue

        if on_disk or (head.startswith(SHEBANG) and not head.startswith(NOT_A_SHEBANG)):
            found.append(name)

    return found


class SourceCredentialsLike(Protocol):
    kind: str
    token: str
    username: str | None
    base_url: str | None


class Publisher:
    """Turns a project directory into a pushed repository on the host its [source_host] names.

    No secrets are written: the deploy workflow needs them, but which ones and
    from where is the operator's call — DEPLOY.md in the project lists them.
    `credentials` (kind, token, username, base_url) override the environment's.
    """

    def __init__(
        self, project: Path, credentials: SourceCredentialsLike | None = None
    ) -> None:
        self.project = Path(project)
        self.credentials = credentials

    def push(self, private: bool = False, branch: str = "main") -> str:
        config = self._config()
        repo = self.initialize(branch)

        if not isinstance(config.source_host, SupportsRepoCreation):
            raise TemplateError(
                f"{cast(SourceHost, config.source_host).name} cannot create repositories; create it by hand and push"
            )

        url = config.source_host.create_repository(
            config.source_host.repo,
            description=Manifest.of(self.project).project.get("description", ""),
            private=private,
        )

        if not repo.remote_url():
            repo.add_remote(url)

        try:
            repo.push_upstream(branch)
        except subprocess.CalledProcessError as e:
            raise TemplateError(
                f"push failed: {e.stderr.strip() if e.stderr else e}"
            ) from e

        return url

    def initialize(self, branch: str = "main") -> Repository:
        """The project as a git repository with the platform's hooks and everything committed."""
        repo = (
            Repository(self.project)
            if (self.project / ".git").exists()
            else Repository.init(self.project, branch=branch)
        )

        wired.gitflow(repo).install_hooks()
        repo.add_all()
        repo.mark_executable(executable_files(self.project, repo.file_modes()))

        if not repo.is_clean():
            repo.commit("chore: bootstrap project from action-platform")

        return repo

    def _config(self) -> Config:
        config = Config.from_toml(self.project / CONFIG_FILE)
        credentials = self.credentials

        if (
            credentials is not None
            and credentials.token
            and config.source_host is not None
        ):
            config.source_host = wiring.builder("source_host")(
                credentials.kind,
                config.source_host.repo,
                base_url=credentials.base_url,
                token=credentials.token,
                username=credentials.username,
            )

        if config.source_host is None:
            raise TemplateError(
                "platform.toml has no [source_host], so the repository has no owner: generate the project "
                "with an owner (init --owner, projects_init owner=…), or add [source_host] with "
                'kind and repo = "<owner>/<name>" to platform.toml'
            )

        return config


def push_project(
    project: Path,
    private: bool = False,
    branch: str = "main",
    credentials: SourceCredentialsLike | None = None,
) -> str:
    """git init, first commit, create the remote via [source_host], push."""
    return Publisher(project, credentials).push(private, branch)
