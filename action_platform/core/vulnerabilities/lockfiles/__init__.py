"""Which file of a repository pins its dependencies, the file next to it that names the direct ones, and the parser that reads them.

A parser is `(path, text, companion) -> list[Package]`; a new ecosystem is one more `Lockfile` in `LOCKFILES`."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from action_platform.core.vulnerabilities.lockfiles import (
    dotnet,
    elixir,
    golang,
    java,
    node,
    php,
    python,
    ruby,
    rust,
    swift,
)
from action_platform.core.vulnerabilities.packages import Package

Parser = Callable[[str, str, "str | None"], list[Package]]


@dataclass(frozen=True)
class Lockfile:
    pattern: re.Pattern[str]
    parse: Parser
    companion: str | None = None

    def matches(self, filename: str) -> bool:
        return self.pattern.fullmatch(filename) is not None


def _exact(name: str) -> re.Pattern[str]:
    return re.compile(re.escape(name))


LOCKFILES: tuple[Lockfile, ...] = (
    Lockfile(_exact("poetry.lock"), python.poetry_lock, "pyproject.toml"),
    Lockfile(_exact("uv.lock"), python.uv_lock, "pyproject.toml"),
    Lockfile(re.compile(r"requirements[\w.\-]*\.txt"), python.requirements),
    Lockfile(_exact("package-lock.json"), node.package_lock, "package.json"),
    Lockfile(_exact("pnpm-lock.yaml"), node.pnpm_lock, "package.json"),
    Lockfile(_exact("yarn.lock"), node.yarn_lock, "package.json"),
    Lockfile(_exact("go.mod"), golang.go_mod),
    Lockfile(_exact("go.sum"), golang.go_sum, "go.mod"),
    Lockfile(_exact("Cargo.lock"), rust.cargo_lock),
    Lockfile(_exact("composer.lock"), php.composer_lock, "composer.json"),
    Lockfile(_exact("Gemfile.lock"), ruby.gemfile_lock),
    Lockfile(_exact("pom.xml"), java.pom_xml),
    Lockfile(_exact("packages.lock.json"), dotnet.packages_lock),
    Lockfile(_exact("mix.lock"), elixir.mix_lock, "mix.exs"),
    Lockfile(_exact("Package.resolved"), swift.package_resolved, "Package.swift"),
)


MANIFESTS = frozenset(lock.companion for lock in LOCKFILES if lock.companion)


def lockfile_of(filename: str) -> Lockfile | None:
    return next((lock for lock in LOCKFILES if lock.matches(filename)), None)


def tracked(path: str) -> bool:
    """Whether `path` is a lockfile a parser reads or the manifest next to one."""
    name = path.rsplit("/", 1)[-1]

    return lockfile_of(name) is not None or name in MANIFESTS


def parse(path: str, text: str, companion: str | None = None) -> list[Package]:
    """The packages `path` pins; empty for a file no parser reads or cannot make sense of."""
    lock = lockfile_of(path.rsplit("/", 1)[-1])

    if lock is None:
        return []

    try:
        return lock.parse(path, text, companion)
    except (ValueError, KeyError, TypeError, AttributeError, IndexError):
        return []
