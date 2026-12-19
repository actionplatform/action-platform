"""Apps: rows, details and what adding, removing or syncing one answers."""

from __future__ import annotations

from typing import Any

from pydantic import Field

from action_platform.remote.schemas.base import Open
from action_platform.remote.schemas.project import InstallReport


class AppRow(Open):
    id: str
    name: str
    url: str
    exists: bool = True
    language: str | None = None
    type: str | None = None
    last_version: str | None = None
    branch: str | None = None


class AppAdded(Open):
    id: str
    registry_id: str
    name: str
    installed: list[str] | None = None
    report: InstallReport | None = None


class AppEntry(Open):
    id: str
    name: str
    url: str
    path: str = ""
    default_branch: str = ""
    installed: list[str] | None = None


class AppDetail(Open):
    id: str
    url: str
    default_branch: str = ""
    project: dict[str, Any] = Field(default_factory=dict)
    source_host: dict[str, Any] = Field(default_factory=dict)
    deploy: dict[str, Any] = Field(default_factory=dict)
    release: dict[str, Any] = Field(default_factory=dict)
    services: dict[str, Any] = Field(default_factory=dict)
    last_version: str | None = None
    branch: str | None = None
    latest_tag: str | None = None
    clean: bool | None = None
    omitted: list[str] = Field(default_factory=list)


class MovedProject(Open):
    id: str
    name: str
    slug: str = ""


class AppMove(Open):
    id: str
    registry_id: str
    name: str
    from_project: MovedProject
    to_project: MovedProject
    moved: bool


class AppsMoved(Open):
    dry_run: bool
    project: MovedProject
    apps: list[AppMove] = Field(default_factory=list)


class AppRemoval(Open):
    id: str
    registry_id: str
    name: str
    scopes: int = 0
    deployments: int = 0
    readiness: int = 0
    vulnerabilities: int = 0
    scanned: bool = False
    jobs: int = 0
    ci_link: bool = False
    code_host: bool = False
    protection: bool = False
    adoption: bool = False
    open_sessions: int = 0
    drafts: bool = False
    manifest: bool | None = None
    lost: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
