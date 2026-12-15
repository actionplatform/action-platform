"""Branch protection of an app on its code host."""

from __future__ import annotations

from action_platform.remote.schemas.base import Open, UtcDateTime


class ProtectionRule(Open):
    rule: str
    label: str
    mode: str
    detail: str = ""


class ProtectionState(Open):
    host: str
    active: bool
    branches: list[str] = []
    checks: list[str] = []
    rules: list[ProtectionRule] = []
    drift: list[str] = []
    error: str | None = None
    changed_by: str | None = None
    bypass: str | None = None


class Protection(Open):
    enforce: bool
    source: str
    organization_default: bool
    branches: list[str] = []
    state: ProtectionState | None = None
    checked_at: UtcDateTime | None = None
    applied_at: UtcDateTime | None = None
    job_id: str | None = None


class ProtectionDefault(Open):
    enforce: bool
