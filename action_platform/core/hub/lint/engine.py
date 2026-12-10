"""Runs a kind's rules over a package and turns the findings into a score."""

from __future__ import annotations

from collections.abc import Mapping

from action_platform.core.exception import ActionPlatformError
from action_platform.core.hub.lint.context import Context
from action_platform.core.hub.lint.models import (
    DEFAULT_MINIMUM,
    EXCELLENT,
    RULESET_VERSION,
    Band,
    Finding,
    Report,
    Rule,
    Severity,
)
from action_platform.core.hub.lint.rules import REGISTRY


def rules_for(kind: str) -> tuple[Rule, ...]:
    if kind not in REGISTRY:
        raise ActionPlatformError(
            f"Unknown hub kind: {kind!r} (expected {', '.join(sorted(REGISTRY))})"
        )

    return REGISTRY[kind]


def band_of(score: int, minimum: int, hard: bool) -> Band:
    if hard or score < minimum:
        return Band.BLOCKED

    return Band.EXCELLENT if score >= EXCELLENT else Band.GOOD


def lint(
    kind: str,
    package: Mapping[str, bytes],
    minimum: int = DEFAULT_MINIMUM,
    slug: str | None = None,
    previous: str | None = None,
) -> Report:
    """The report for `package` of `kind`; `slug` and `previous` (the last published version) feed the name and version rules."""
    rules = rules_for(kind)
    context = Context.build(kind, package, slug, previous)
    findings: list[Finding] = []
    hard: list[Finding] = []
    score = 100

    for rule in rules:
        detail = rule.check(context)

        if detail is None:
            continue

        finding = Finding(
            rule.id, rule.severity, rule.weight, rule.message, rule.fix, detail
        )

        if rule.severity is Severity.HARD:
            hard.append(finding)
        else:
            score -= rule.weight

        findings.append(finding)

    final = 0 if hard else max(score, 0)

    return Report(
        kind=kind,
        score=final,
        band=band_of(final, minimum, bool(hard)),
        minimum=minimum,
        ruleset_version=RULESET_VERSION,
        findings=findings,
        hard_failures=hard,
    )
