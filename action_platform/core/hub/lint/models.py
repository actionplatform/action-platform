"""Rules, findings and the report a lint run produces."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from action_platform.core.hub.lint.context import Context

RULESET_VERSION = "1.0.0"
DEFAULT_MINIMUM = 70
EXCELLENT = 90


class Severity(str, Enum):
    HARD = "hard"
    SOFT = "soft"


class Band(str, Enum):
    EXCELLENT = "excellent"
    GOOD = "good"
    BLOCKED = "blocked"


Check = Callable[["Context"], "str | None"]


@dataclass(frozen=True)
class Rule:
    """One check: `check` returns None when it passes, else what is wrong."""

    id: str
    severity: Severity
    weight: int
    message: str
    fix: str
    check: Check


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: Severity
    weight: int
    message: str
    fix: str
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "rule": self.rule,
            "severity": self.severity.value,
            "weight": self.weight,
            "message": self.message,
            "fix": self.fix,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class Report:
    kind: str
    score: int
    band: Band
    minimum: int
    ruleset_version: str
    findings: list[Finding] = field(default_factory=list)
    hard_failures: list[Finding] = field(default_factory=list)

    @property
    def accepted(self) -> bool:
        return not self.hard_failures and self.score >= self.minimum

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "score": self.score,
            "band": self.band.value,
            "minimum": self.minimum,
            "accepted": self.accepted,
            "ruleset_version": self.ruleset_version,
            "findings": [finding.to_dict() for finding in self.findings],
            "hard_failures": [finding.to_dict() for finding in self.hard_failures],
        }
