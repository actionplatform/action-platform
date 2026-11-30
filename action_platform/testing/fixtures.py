"""Shared base classes and builders for the unittest suites."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import keyring
from keyring.backend import KeyringBackend
from keyring.backends import fail

from action_platform.core.process import resolve

GIT_IDENTITY = ["-c", "user.name=t", "-c", "user.email=t@t"]


def git(cwd: Path, *args: str) -> str:
    result = subprocess.run(
        resolve(["git", *GIT_IDENTITY, *args]),
        cwd=cwd,
        check=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )

    return result.stdout.strip()


class MemoryKeyring(KeyringBackend):
    """An in-memory keyring so tests never reach the machine's own."""

    priority = 1  # type: ignore[assignment]

    def __init__(self) -> None:
        super().__init__()
        self.items: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, username: str) -> str | None:
        return self.items.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self.items[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        if (service, username) not in self.items:
            raise keyring.errors.PasswordDeleteError(username)

        del self.items[(service, username)]


class TempCase(unittest.TestCase):
    """A fresh temporary directory in `self.tmp_path` and an isolated copy of the environment per test, logged in nowhere."""

    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp_path = Path(tmp.name).resolve()
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.setenv("AP_HOME", home.name)

        for name in ("AP_SERVER", "AP_TOKEN", "AP_SCOPE", "AP_PROFILE"):
            self.delenv(name)

        self.keyring = MemoryKeyring()
        self.use_keyring(self.keyring)
        self.setenv("GIT_AUTHOR_NAME", "t")
        self.setenv("GIT_AUTHOR_EMAIL", "t@t")
        self.setenv("GIT_COMMITTER_NAME", "t")
        self.setenv("GIT_COMMITTER_EMAIL", "t@t")

    def use_keyring(self, backend: KeyringBackend | None = None) -> None:
        """Swap the keyring for `backend` (the failing one by default); undone after the test."""
        previous = keyring.get_keyring()
        keyring.set_keyring(backend or fail.Keyring())
        self.addCleanup(keyring.set_keyring, previous)

    def setenv(self, name: str, value: str) -> None:
        os.environ[name] = value

    def delenv(self, name: str) -> None:
        os.environ.pop(name, None)

    def patch(
        self, target: Any, attribute: str | None = None, value: Any = None
    ) -> Any:
        """`patch(obj, "attr", value)` or `patch("dotted.path", value=...)`; undone after the test."""
        if isinstance(target, str) and attribute is None:
            patcher = mock.patch(target, value)
        elif isinstance(target, str):
            patcher = mock.patch(f"{target}.{attribute}", value)
        else:
            patcher = mock.patch.object(target, attribute, value)

        started = patcher.start()
        self.addCleanup(patcher.stop)

        return started


def repo_with_origin(
    root: Path, files: dict[str, str] | None = None, message: str = "chore: init"
) -> Path:
    """A working clone at root/work with a bare origin at root/origin.git and one commit on main."""
    origin = root / "origin.git"
    git(root, "init", "-q", "--bare", "-b", "main", str(origin))
    work = root / "work"
    git(root, "clone", "-q", str(origin), str(work))

    for rel, text in (files or {"README.md": "x\n"}).items():
        path = work / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    git(work, "add", "-A")
    git(work, "commit", "-qm", message)
    git(work, "push", "-q", "-u", "origin", "main")

    return work


PLATFORM = """
[project]
name = "demo"
type = "web"
language = "python"

[source_host]
kind = "github"
repo = "acme/demo"
"""


def platform_repo(root: Path) -> Path:
    """The API fixture: a platform project on main, tagged v1.2.3, with a feature/1 branch on top."""
    repo = root / "demo"
    repo.mkdir()
    (repo / "platform.toml").write_text(PLATFORM, encoding="utf-8")
    (repo / "LAST_VERSION").write_text("1.2.3\n", encoding="utf-8")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "receive.denyCurrentBranch", "updateInstead")
    git(repo, "config", "maintenance.auto", "false")
    git(repo, "config", "gc.auto", "0")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "chore: bootstrap project")
    git(repo, "tag", "v1.2.3")
    git(repo, "checkout", "-q", "-b", "feature/1")
    (repo / "a.txt").write_text("a", encoding="utf-8")
    git(repo, "add", "a.txt")
    git(repo, "commit", "-q", "-m", "feat: add a")

    return repo


def git_repo(
    root: Path,
    files: dict[str, str],
    message: str = "chore: init",
    branch: str = "main",
) -> Path:
    root.mkdir(parents=True, exist_ok=True)

    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    git(root, "init", "-q", "-b", branch)
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", message)

    return root


INDEX = json.dumps(
    {
        "projects": [
            {"id": "web/python/fastapi", "default": True, "description": "FastAPI"}
        ],
        "clouds": [
            {
                "id": "docker",
                "description": "Dockerfile",
                "languages": ["python"],
                "types": ["web"],
            }
        ],
        "services": [{"id": "postgres", "description": "db", "providers": ["docker"]}],
    }
)

COOKIECUTTER = {
    "project_name": "My Project",
    "project_slug": "{{ cookiecutter.project_name|lower|replace(' ', '-') }}",
    "description": "tiny",
    "package_name": "{{ cookiecutter.project_slug|replace('-', '_') }}",
    "github_owner": "",
    "author": "",
    "source_host": ["github", "gitlab", "bitbucket"],
    "license": ["none", "mit", "apache-2.0"],
    "ci": ["github", "gitlab", "jenkins"],
}


def template_repo(
    root: Path,
    type_: str = "web",
    stack: str = "python",
    template: str = "fastapi",
    rendered: bool = False,
) -> Path:
    """A minimal templates repository with one leaf. `rendered=True` adds a README and package so cookiecutter output can be inspected."""
    leaf = root / "projects" / type_ / stack / template
    slug = leaf / "{{cookiecutter.project_slug}}"
    slug.mkdir(parents=True)
    (leaf / "cookiecutter.json").write_text(
        json.dumps({**COOKIECUTTER, "_language": stack}), encoding="utf-8"
    )
    (slug / "platform.toml").write_text(
        '[project]\nname = "{{ cookiecutter.project_slug }}"\n'
        f'type = "{type_}"\nlanguage = "{stack}"\n'
        'ci = "{{ cookiecutter.ci }}"\n\n'
        '{% if cookiecutter.github_owner %}[source_host]\nkind = "{{ cookiecutter.source_host }}"\n'
        'repo = "{{ cookiecutter.github_owner }}/{{ cookiecutter.project_slug }}"\n{% endif %}',
        encoding="utf-8",
    )
    (slug / "LICENSE").write_text(
        "{{ cookiecutter.license }} {{ cookiecutter.author or cookiecutter.project_name }}\n",
        encoding="utf-8",
    )
    (root / "index.json").write_text(
        json.dumps(
            {
                "projects": [
                    {
                        "id": f"{type_}/{stack}/{template}",
                        "default": True,
                        "description": template,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    (slug / ".code_quality").mkdir()
    (slug / ".code_quality" / "ruff.toml").write_text(
        "line-length = 79\n", encoding="utf-8"
    )
    (slug / ".github" / "workflows").mkdir(parents=True)

    for w in ["code-quality.yml", "gitflow.yml"]:
        (slug / ".github" / "workflows" / w).write_text("name: x\n", encoding="utf-8")

    (slug / ".gitlab-ci.yml").write_text("image: x\n", encoding="utf-8")
    (slug / "Jenkinsfile").write_text("pipeline {}\n", encoding="utf-8")
    (slug / "bitbucket-pipelines.yml").write_text("image: x\n", encoding="utf-8")

    if rendered:
        (slug / "README.md").write_text(
            "# {{ cookiecutter.project_name }}\n{{ cookiecutter.description }}\n",
            encoding="utf-8",
        )
        (slug / "{{cookiecutter.package_name}}").mkdir()
        (slug / "{{cookiecutter.package_name}}" / "__init__.py").write_text(
            "", encoding="utf-8"
        )

    return root


def install_templates(root: Path) -> Path:
    """Templates with the files `action-platform install` borrows: .code_quality and CI files."""
    leaf = root / "projects/web/python/fastapi"
    proj = leaf / "{{cookiecutter.project_slug}}"
    leaf.mkdir(parents=True)
    (leaf / "cookiecutter.json").write_text('{"_language": "python"}', encoding="utf-8")
    (proj / ".code_quality").mkdir(parents=True)
    (proj / ".code_quality/ruff.toml").write_text(
        "line-length = 79\n", encoding="utf-8"
    )
    (proj / ".github/workflows").mkdir(parents=True)

    for w in ["code-quality.yml", "gitflow.yml"]:
        (proj / ".github/workflows" / w).write_text("name: x\n", encoding="utf-8")

    (proj / ".gitlab-ci.yml").write_text("image: x\n", encoding="utf-8")
    (root / "index.json").write_text(
        json.dumps(
            {
                "projects": [
                    {"id": "web/python/fastapi", "default": True, "description": "x"}
                ]
            }
        ),
        encoding="utf-8",
    )

    return root
