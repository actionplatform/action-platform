"""Local checkouts of template repositories: the official one and any the user adds."""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from action_platform.abc.template_store import TemplateStore
from action_platform.core.exception import TemplateError
from action_platform.core.flow.local.git import (
    BadRef,
    UnsafeUrl,
    check_ref,
    check_remote_url,
    git_env,
)
from action_platform.core.process import resolve
from action_platform.runtime import bundled
from action_platform.runtime.logging import logger
from action_platform.runtime.options import CACHE, TemplatesConfig

URL = re.compile(r"^https://[A-Za-z0-9.-]+(:\d+)?/[^\s]+$")


@dataclass(frozen=True)
class TemplateSource:
    """A git repository laid out like actionplatform/templates: index.json plus projects/, cloud/, service/."""

    url: str
    ref: str = "main"
    name: str = ""
    owner: str = ""

    @classmethod
    def parse(cls, spec: str, name: str = "") -> TemplateSource:
        """`url[@ref]`; a local path is accepted as well."""
        url, _, ref = spec.rpartition("@")

        if (
            not url
            or ref.startswith("git")
            or ":" in ref
            or ref.startswith("/")
            or not ref
        ):
            url, ref = spec, "main"

        if not URL.match(url) and not Path(url).exists():
            raise TemplateError(
                f"template source {spec!r} is not an https url or a local path"
            )

        return cls(url=url, ref=ref, name=name)

    @property
    def label(self) -> str:
        return self.name or self.url.rstrip("/").rsplit("/", 1)[-1].removesuffix(".git")

    @staticmethod
    def owner_cache(owner: str) -> Path:
        """Where the clones of one owner's sources live, apart from every other owner's."""
        return (
            CACHE
            / "sources"
            / "owners"
            / hashlib.sha256(owner.encode()).hexdigest()[:16]
        )

    @property
    def cache(self) -> Path:
        key = hashlib.sha256(f"{self.url}@{self.ref}".encode()).hexdigest()[:16]
        root = self.owner_cache(self.owner) if self.owner else CACHE / "sources"

        return root / key


class LocalTemplateStore(TemplateStore):
    """Clones template repositories under the cache directory and keeps them fresh; a refresh that fails falls back to the copy on disk unless `update` insists.

    `config` says where the official templates come from; None reads it from the process environment now.
    """

    def __init__(self, config: TemplatesConfig | None = None) -> None:
        self.config = TemplatesConfig.from_env(os.environ) if config is None else config

    def checkout(self, source: TemplateSource, update: bool = False) -> Path:
        cache = source.cache

        try:
            check_remote_url(source.url)
            check_ref(source.ref)
        except (UnsafeUrl, BadRef) as e:
            raise TemplateError(str(e)) from e

        if not cache.exists():
            logger.info("cloning %s@%s", source.url, source.ref)
            cache.parent.mkdir(parents=True, exist_ok=True)
            self._git(
                "clone",
                "--depth",
                "1",
                "--branch",
                source.ref,
                "--end-of-options",
                source.url,
                str(cache),
            )

            return cache

        try:
            self._git(
                "-C",
                str(cache),
                "fetch",
                "--depth",
                "1",
                "--quiet",
                "--end-of-options",
                "origin",
                source.ref,
            )
            self._git("-C", str(cache), "checkout", "--quiet", "--force", "FETCH_HEAD")
        except TemplateError as e:
            if update:
                raise

            logger.warning(
                "source %s not refreshed (%s); using local copy", source.label, e
            )

        return cache

    def official(self, update: bool = False) -> Path:
        """The official templates: ACTION_PLATFORM_TEMPLATES when set, a cached clone of ACTION_PLATFORM_TEMPLATES_REPO when set, else the copy shipped with the package."""
        local = self.config.dir

        if local is not None:
            path = Path(local).expanduser()

            if not path.exists():
                raise TemplateError(
                    f"ACTION_PLATFORM_TEMPLATES points to missing path: {path}"
                )

            return path

        cache = self.config.cache

        if not self.config.repo:
            return bundled.extract_templates(cache)

        if not cache.exists():
            logger.info("cloning %s", self.config.repo)
            cache.parent.mkdir(parents=True, exist_ok=True)
            self._git(
                "clone",
                "--depth",
                "1",
                "--branch",
                self.config.ref,
                self.config.repo,
                str(cache),
            )

            return cache

        try:
            self._git("-C", str(cache), "pull", "--ff-only", "--quiet")
        except TemplateError as e:
            if update:
                raise

            logger.warning("templates cache not refreshed (%s); using local copy", e)

        return cache

    @staticmethod
    def _git(*args: str) -> None:
        result = subprocess.run(
            resolve(["git", *args]),
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            env=git_env(),
        )

        if result.returncode != 0:
            raise TemplateError(result.stderr.strip() or "git failed")
