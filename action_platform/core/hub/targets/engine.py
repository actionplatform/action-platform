"""Scores a package per declared target; the overall score is the minimum over the targets."""

from __future__ import annotations

from dataclasses import dataclass, field

from action_platform.core.hub.lint import lint
from action_platform.core.hub.lint.context import Context
from action_platform.core.hub.lint.engine import band_of
from action_platform.core.hub.lint.models import (
    DEFAULT_MINIMUM,
    RULESET_VERSION,
    Report,
    Severity,
)
from action_platform.core.hub.targets import registry, variants
from action_platform.core.hub.targets.models import Package


@dataclass(frozen=True)
class TargetsReport:
    score: int
    minimum: int
    targets: dict[str, Report] = field(default_factory=dict)

    @property
    def accepted(self) -> bool:
        return all(report.accepted for report in self.targets.values())

    def to_dict(self) -> dict:
        return {
            "score": self.score,
            "minimum": self.minimum,
            "accepted": self.accepted,
            "targets": {
                name: report.to_dict() for name, report in sorted(self.targets.items())
            },
        }


def declared(package: Package) -> list[str]:
    """The targets the SKILL.md frontmatter declares."""
    value = (Context.build("skill", package).manifest or {}).get("targets")

    if isinstance(value, str):
        return [value]

    return [item for item in value or [] if isinstance(item, str)]


def render(target: str, package: Package) -> dict[str, bytes]:
    """The package in `target`'s layout, its variant applied."""
    adapter = registry.get(target)

    return adapter.render(variants.resolve(package, target))


def lint_target(
    target: str,
    package: Package,
    minimum: int = DEFAULT_MINIMUM,
    slug: str | None = None,
    previous: str | None = None,
) -> Report:
    """The base lint of the target's resolved package plus the findings of its adapter."""
    adapter = registry.get(target)
    resolved = variants.resolve(package, target)
    base = lint("skill", resolved, minimum, slug, previous)
    extra = adapter.validate(resolved, slug)
    hard = [*base.hard_failures, *[f for f in extra if f.severity is Severity.HARD]]
    soft = sum(f.weight for f in extra if f.severity is Severity.SOFT)
    score = 0 if hard else max(base.score - soft, 0)

    return Report(
        kind=f"skill:{target}",
        score=score,
        band=band_of(score, minimum, bool(hard)),
        minimum=minimum,
        ruleset_version=RULESET_VERSION,
        findings=[*base.findings, *extra],
        hard_failures=hard,
    )


def lint_targets(
    package: Package,
    targets: list[str] | None = None,
    minimum: int = DEFAULT_MINIMUM,
    slug: str | None = None,
    previous: str | None = None,
) -> TargetsReport:
    """One report per target (the declared ones by default); the score is the lowest of them."""
    chosen = declared(package) if targets is None else targets

    for name in chosen:
        registry.get(name)

    reports = {
        name: lint_target(name, package, minimum, slug, previous) for name in chosen
    }

    if not reports:
        base = lint("skill", package, minimum, slug, previous)

        return TargetsReport(base.score, minimum, {"canonical": base})

    return TargetsReport(min(r.score for r in reports.values()), minimum, reports)
