"""Deploys, deploy targets, deployments, scopes and readiness."""

from __future__ import annotations

from pydantic import BaseModel, Field

from action_platform.remote.schemas.base import Open, UtcDateTime


class DeployResult(BaseModel):
    target: str
    ok: bool
    version: str
    url: str | None = None
    error: str | None = None
    failure: str | None = None


class RolledBack(BaseModel):
    rolled_back_to: str


class DeployTargetRow(Open):
    name: str
    kind: str
    run_by: str
    stages: list[str] = []
    workflow: str | None = None
    job: str | None = None


class DeploymentRow(Open):
    id: str
    target: str
    kind: str
    stage: str | None = None
    version: str
    status: str
    executor: str
    job_id: str | None = Field(default=None, exclude=True)
    synced_at: str | None = None
    url: str | None = None
    actor: str | None = None
    error: str | None = None
    started_at: str | None = None
    finished_at: str | None = None
    verified_at: str | None = None
    stale: bool = False


class DeploymentStatus(Open):
    id: str
    target: str
    stage: str | None = None
    version: str
    status: str
    finished: bool
    error: str | None = None


class ScopeSpecRow(Open):
    name: str
    kind: str
    criticality: str


class ScopeSpecs(Open):
    items: list[ScopeSpecRow]
    kinds: list[str]
    criticalities: list[str]


class ScopeRow(ScopeSpecRow):
    id: str
    created_at: UtcDateTime


class Scopes(Open):
    items: list[ScopeRow]
    kinds: list[str]
    criticalities: list[str]
    default_kind: str = "web"


class ReadinessCheck(Open):
    id: str
    ok: bool
    detail: str = ""
    level: str = "target"
    severity: str = "error"
    fix: str | None = None
    target: str | None = None


class ReadinessRow(Open):
    stage: str
    status: str
    verdict: str
    ok: bool | None = None
    checks: list[ReadinessCheck] = Field(default_factory=list)
    job_id: str | None = None
    checked_at: UtcDateTime | None = None
    updated_at: UtcDateTime | None = None


class ReadinessQueued(Open):
    jobs: list[str]
    readiness: list[ReadinessRow]


class ScopeSummary(Open):
    target: str
    stage: str | None = None
    id: str
    version: str
    status: str
    executor: str
    stale: bool = False
    started_at: str | None = None
    finished_at: str | None = None
    live_version: str | None = None
    live_at: str | None = None


class Deployments(Open):
    targets: list[DeployTargetRow]
    summary: list[ScopeSummary] = Field(default_factory=list)
    deployments: list[DeploymentRow]
    error: str | None = None


class ScopeTornDown(Open):
    scope: str
    target: str | None = None


class NameMoveTarget(Open):
    target: str
    kind: str
    version: str
    old: dict[str, str] = Field(default_factory=dict)
    url: str | None = None


class NameMove(Open):
    scope: str
    old_prefix: str
    new_prefix: str
    targets: list[NameMoveTarget]
    dry_run: bool
    job: str | None = None
    status: str | None = None
    poll: str | None = None


class Diagnosis(BaseModel):
    target: str
    ok: bool
    status: str
    url: str | None = None
    details: dict[str, str]
