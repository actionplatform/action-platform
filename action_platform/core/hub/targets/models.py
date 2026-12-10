"""The adapter contract: where a target installs, how it validates and renders a package."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from enum import Enum
from pathlib import Path

from action_platform.core.hub.lint.context import Context
from action_platform.core.hub.lint.models import Finding, Rule

Package = Mapping[str, bytes]


class Scope(str, Enum):
    USER = "user"
    PROJECT = "project"


class Adapter(ABC):
    """One target: `rules` feed `validate`, `render` and `install_path` place the skill."""

    name: str
    rules: tuple[Rule, ...] = ()

    def validate(self, package: Package, slug: str | None = None) -> list[Finding]:
        """The findings of the target's rules over the (variant-resolved) package."""
        context = Context.build("skill", package, slug)
        findings = []

        for rule in self.rules:
            detail = rule.check(context)

            if detail is None:
                continue

            findings.append(
                Finding(
                    rule.id,
                    rule.severity,
                    rule.weight,
                    rule.message,
                    rule.fix,
                    detail,
                )
            )

        return findings

    @abstractmethod
    def render(self, package: Package) -> dict[str, bytes]:
        """The canonical skill folder in the target's layout."""

    @abstractmethod
    def install_path(self, scope: Scope, slug: str, root: Path | None = None) -> Path:
        """The folder the skill installs into for `scope`; `root` is the project root."""
