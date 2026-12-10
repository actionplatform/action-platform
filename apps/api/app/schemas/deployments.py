from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, field_validator, model_validator

from app.core.shared.traffic import target_percent
from app.schemas.briefs import BriefView
from app.schemas.common import UtcDateTime


class DeployRequest(BaseModel):
    stage: str | None = None
    scope: str | None = None
    dry_run: bool = True
    version: str | None = None
    target: str | None = None
    force: bool = False
    skip_gates: list[str] | None = None
    reason: str | None = None
    strategy: str | None = None
    strategy_config: dict[str, Any] | None = None
    safety: dict[str, Any] | None = None

    @property
    def forced_reason(self) -> str | None:
        """Why the deploy was forced past a blocked readiness or skipped gates; None when it did neither."""
        bypassed = self.force or bool(self.skip_gates)

        return ((self.reason or "").strip() or None) if bypassed else None


def _json(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return None

    return value


class DeployResult(BaseModel):
    target: str
    ok: bool
    version: str
    url: str | None = None
    error: str | None = None
    failure: str | None = None


class Diagnosis(BaseModel):
    ok: bool
    target: str
    status: str = ""
    version: str | None = None
    url: str | None = None
    details: dict[str, str] = {}


class TargetRow(BaseModel):
    name: str
    kind: str
    run_by: str
    stages: list[str] = []
    workflow: str | None = None
    job: str | None = None


class Traffic(BaseModel):
    current_version: str | None = None
    new_version: str | None = None
    current_percent: int
    new_percent: int
    current_release: str | None = None
    new_release: str | None = None
    observed: bool = False
    first_deploy: bool = False
    at: UtcDateTime | None = None
    step: int | None = None


class DeploymentRow(BaseModel):
    id: str
    target: str
    kind: str
    stage: str | None = None
    version: str
    release_id: str | None = None
    sha: str | None = None
    status: str
    executor: str
    job_id: str | None = None
    ci_run_id: str | None = None
    url: str | None = None
    actor: str | None = None
    error: str | None = None
    started_at: UtcDateTime | None = None
    finished_at: UtcDateTime | None = None
    verified_at: UtcDateTime | None = None
    synced_at: UtcDateTime
    strategy: str = "recreate"
    strategy_config: dict[str, Any] | None = None
    safety: dict[str, Any] | None = None
    operations: list[str] | None = None
    force_reason: str | None = None
    skipped_gates: list[str] | None = None
    traffic: Traffic | None = None
    stale: bool = False

    @field_validator(
        "strategy_config", "safety", "operations", "skipped_gates", mode="before"
    )
    @classmethod
    def _decoded(cls, value: Any) -> Any:
        return _json(value)

    @field_validator("strategy", mode="before")
    @classmethod
    def _recreate(cls, value: Any) -> Any:
        return value or "recreate"


class ScopeSummary(BaseModel):
    target: str
    stage: str | None = None
    id: str
    version: str
    status: str
    executor: str
    stale: bool = False
    started_at: UtcDateTime | None = None
    finished_at: UtcDateTime | None = None
    live_version: str | None = None
    live_at: UtcDateTime | None = None


class Deployments(BaseModel):
    targets: list[TargetRow]
    summary: list[ScopeSummary] = []
    deployments: list[DeploymentRow]
    error: str | None = None


class DeploymentsPage(Deployments):
    total: int
    page: int
    per: int


class RecordDeploymentRequest(BaseModel):
    target: str
    version: str
    stage: str | None = None
    url: str | None = None
    sha: str | None = None
    ok: bool = True


class StrategyRow(BaseModel):
    id: str
    label: str
    description: str
    config_schema: dict[str, Any]
    needs: list[str]


class DeployStrategies(BaseModel):
    strategies: list[StrategyRow]
    safety_schema: dict[str, Any]


class ScopeStrategy(BaseModel):
    id: str
    supported: bool
    native: bool = False
    missing: list[str] = []
    reason: str | None = None


class StepRow(BaseModel):
    id: str
    position: int
    kind: str
    params: dict[str, Any] = {}
    status: str
    attempts: int = 0
    job_id: str | None = None
    not_before: UtcDateTime | None = None
    started_at: UtcDateTime | None = None
    finished_at: UtcDateTime | None = None
    result: dict[str, Any] | None = None
    target_percent: int | None = None

    @field_validator("params", "result", mode="before")
    @classmethod
    def _decoded(cls, value: Any) -> Any:
        return _json(value)

    @model_validator(mode="after")
    def _target(self) -> StepRow:
        if self.target_percent is None:
            self.target_percent = target_percent(self.kind, self.params)

        return self


class DeploymentEventRow(BaseModel):
    id: str
    kind: str
    title: str
    detail: str | None = None
    actor: str | None = None
    at: UtcDateTime


class DeploymentControl(BaseModel):
    deployment: DeploymentRow
    steps: list[StepRow]
    queued: bool = False
    live: str | None = None


class DeployFixPromptView(BriefView):
    pass
