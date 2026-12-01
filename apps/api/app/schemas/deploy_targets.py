from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.briefs import BriefView

OverlayState = Literal["not_needed", "missing", "pending", "applied"]


class DeployTargetRequest(BaseModel):
    name: str | None = None
    kind: str
    run_by: str = "platform"
    stages: list[str] = Field(default_factory=list)
    workflow: str | None = None
    job: str | None = None
    version_parameter: str | None = None
    stage_parameter: str | None = None
    observe: bool | None = None
    options: dict[str, Any] = Field(default_factory=dict)
    overlay: bool = False


class DeployTargetRow(BaseModel):
    name: str
    kind: str
    run_by: str
    stages: list[str]
    workflow: str
    job: str
    version_parameter: str
    stage_parameter: str
    observe: bool | None
    options: dict[str, Any]
    legacy: bool
    legacy_names: list[str] = Field(default_factory=list)
    overlay: OverlayState
    overlay_name: str | None = None
    guarded: bool = False


class DeployKindRow(BaseModel):
    kind: str
    label: str
    source: Literal["builtin", "plugin", "overlay"]
    plugin: str | None = None
    connected: bool
    reason: str | None = None
    overlay: str | None = None
    icon: str | None = None
    description: str = ""


class DeployTargetList(BaseModel):
    targets: list[DeployTargetRow]
    kinds: list[DeployKindRow]
    scopes: list[str]
    guarded_scopes: list[str]
    runners: list[str]
    overlaps: dict[str, list[str]]
    pending: bool
    held: dict[str, Any] | None = None


class RollbackPromptView(BriefView):
    pass


class MigrateNameRequest(BaseModel):
    scope: str = Field(min_length=1, max_length=255)
    dry_run: bool = True


class NameMoveTarget(BaseModel):
    target: str
    kind: str
    version: str
    old: dict[str, str] = Field(default_factory=dict)
    url: str | None = None


class NameMoveView(BaseModel):
    scope: str
    old_prefix: str
    new_prefix: str
    targets: list[NameMoveTarget]
    dry_run: bool
    job: str | None = None
    status: str | None = None
    poll: str | None = None
