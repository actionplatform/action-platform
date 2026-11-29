"""What a deploy target answers when a strategy asks it for one step: the operation ids, the context each call receives and the result it returns."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from action_platform.core.context import Context

OPERATIONS = (
    "deploy_new",
    "shift",
    "mirror",
    "replace",
    "retire_old",
    "rollback",
    "health",
    "status",
)
STATES = ("running", "succeeded", "failed")
FIRST_DEPLOY = "first deploy: no previous version to shift traffic from"
APPROVAL_SKIPPED = "first deploy: approval skipped by the target's safety settings"
ALREADY_LIVE = "the new version already serves all traffic: no previous version to shift traffic from"
SPLITS = ("deploy_new", "shift", "replace")
NEEDLESS = ("shift", "replace", "pause", "retire_old", "health")


@dataclass
class OperationResult:
    """`ok` false is a refusal or a failure the platform acts on; `data["state"]` in `STATES` says an operation is still running (it is then followed with `status`) or how one that was running ended."""

    ok: bool
    detail: str = ""
    external_ref: str | None = None
    data: dict[str, Any] = field(default_factory=dict)

    @property
    def state(self) -> str | None:
        found = self.data.get("state")

        return found if found in STATES else None

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "detail": self.detail,
            "external_ref": self.external_ref,
            "data": dict(self.data),
        }

    @classmethod
    def of(cls, raw: dict[str, Any] | None) -> OperationResult | None:
        if not raw:
            return None

        return cls(
            ok=bool(raw.get("ok")),
            detail=str(raw.get("detail") or ""),
            external_ref=raw.get("external_ref"),
            data=dict(raw.get("data") or {}),
        )


@dataclass
class OperationContext:
    """One call of one step: the app, the release and the scope, the strategy's config, the step's params, and `deploy` — the same Context a deploy receives, with the environment, the identity and the repository at the release tag."""

    app: str
    tag: str
    version: str
    scope: str
    strategy: str
    deploy: Context
    config: dict[str, Any] = field(default_factory=dict)
    params: dict[str, Any] = field(default_factory=dict)
    operation: str = ""
    deployment_id: str = ""
    step: int = 0
    external_ref: str | None = None
    data: dict[str, Any] = field(default_factory=dict)

    @property
    def env(self) -> dict[str, str]:
        return self.deploy.env

    def identity_token(self, audience: str) -> str | None:
        return self.deploy.identity_token(audience)


def serves_alone(kind: str, params: dict[str, Any], result: OperationResult) -> bool:
    """Whether a step that aimed the new version below 100% left it serving all traffic with no version beside it: `data["first_deploy"]`, or a reported `data["traffic"]` at 100% with no `current_version`."""
    if kind not in SPLITS or not result.ok or result.state in ("running", "failed"):
        return False

    if _share(params.get("upto", params.get("weight", 100))) >= 100:
        return False

    if result.data.get("first_deploy"):
        return True

    traffic = result.data.get("traffic")

    return (
        isinstance(traffic, dict)
        and _share(traffic.get("new_percent")) >= 100
        and not traffic.get("current_version")
    )


def needless(kinds: list[str], checked: bool) -> list[int]:
    """The indexes of the steps left to run that have nothing to do once the new version serves alone: every shift, wait and retire, and every health check but one, kept unless one already ran."""
    keep = not checked
    found: list[int] = []

    for i, kind in enumerate(kinds):
        if kind == "health" and keep:
            keep = False
        elif kind in NEEDLESS:
            found.append(i)

    return found


def _share(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


__all__ = [
    "ALREADY_LIVE",
    "APPROVAL_SKIPPED",
    "FIRST_DEPLOY",
    "OPERATIONS",
    "STATES",
    "OperationContext",
    "OperationResult",
    "needless",
    "serves_alone",
]
