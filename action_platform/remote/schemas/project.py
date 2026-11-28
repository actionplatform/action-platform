"""A project on this machine: generated, pushed, installed, configured."""

from __future__ import annotations

from pydantic import BaseModel, Field

from action_platform.remote.schemas.base import Open


class Generated(BaseModel):
    path: str
    template: str
    cloud: str | None = None
    owner: str = ""
    author: str = ""
    license: str = "none"


class Pushed(BaseModel):
    remote: str


class CloudSet(BaseModel):
    path: str
    deploy_target: str


class ServiceAdded(BaseModel):
    path: str
    provider: str


class InstallSeed(BaseModel):
    file: str
    version: str
    source: str


class InstallPlan(BaseModel):
    path: str
    language: str
    type: str
    ci: str
    detected_ci: list[str] = []
    warnings: list[str] = []
    ci_snippet: str = ""
    seeds: list[InstallSeed] = []
    created: list[str]
    kept: list[str]
    hooks_installed: bool
    hooks_preserved: list[str]
    hooks_skipped: str | None = None
    dry_run: bool


class ProjectInfo(Open):
    name: str | None = None
    type: str | None = None
    language: str | None = None


class HooksInstalled(BaseModel):
    installed: bool
    directory: str | None = None
    preserved: list[str]
    skipped: str | None = None


class InstallReport(Open):
    ci: str
    detected_ci: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    ci_snippet: str = ""
