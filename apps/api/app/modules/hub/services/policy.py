"""The limits a publish is held to: size per kind, the minimum quality score and the organization's quota."""

from __future__ import annotations

from dataclasses import dataclass, field

from action_platform.core.hub.lint import DEFAULT_MINIMUM
from app.modules.hub.models import Kind

MIB = 1024 * 1024


def default_limits() -> dict[Kind, int]:
    return {Kind.SKILL: MIB, Kind.PLUGIN: MIB, Kind.ASSET: 5 * MIB}


@dataclass(frozen=True)
class Policy:
    limits: dict[Kind, int] = field(default_factory=default_limits)
    minimum: int = DEFAULT_MINIMUM
    quota: int = 100 * MIB

    def limit(self, kind: Kind) -> int:
        return self.limits.get(kind, MIB)

    def minimum_for(self, organization_id: str) -> int:
        return self.minimum

    def quota_for(self, organization_id: str) -> int:
        return self.quota
