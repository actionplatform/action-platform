from __future__ import annotations

from pydantic import BaseModel

from app.schemas.common import UtcDateTime
from app.schemas.configuration import AppConfigBody, Changes
from app.schemas.integrations import HostRow
from app.schemas.projects import InstallReport
from app.schemas.templates import GitflowRules


class AppRow(BaseModel):
    id: str
    name: str
    url: str
    exists: bool
    language: str | None = None
    type: str | None = None
    deploy_target: str | None = None
    last_version: str | None = None
    branch: str | None = None


class AppEntry(BaseModel):
    id: str
    name: str
    url: str
    default_branch: str = ""
    installed: list[str] | None = None
    report: InstallReport | None = None


class AppMeta(BaseModel):
    name: str = ""
    type: str | None = None
    stack: str | None = None
    template: str | None = None
    language: str | None = None
    ci: str | None = None


class AppComponent(BaseModel):
    name: str
    path: str
    last_version: str | None = None


class OperationalLink(BaseModel):
    kind: str
    url: str
    scope: str | None = None


class AppDetail(BaseModel):
    id: str
    url: str
    default_branch: str = ""
    project: AppMeta
    source_host: dict[str, str]
    deploy: dict
    release: dict[str, str]
    services: dict
    links: list[OperationalLink] = []
    last_version: str | None = None
    components: list[AppComponent] = []
    branch: str
    latest_tag: str | None = None
    clean: bool
    omitted: list[str] = []
    snapshot_at: UtcDateTime | None = None


class MissingCommit(BaseModel):
    sha: str
    subject: str


class GitflowReport(BaseModel):
    branch: str
    problems: list[str]
    checked_commits: int
    ok: bool
    stable: str | None = None
    behind: list[MissingCommit] = []
    hooks: list[str] = []


class Commit(BaseModel):
    sha: str
    subject: str
    author: str
    date: str


class Branch(BaseModel):
    name: str
    date: str
    sha: str | None = None
    kind: str | None = None
    protected: bool
    stable: bool = False
    problem: str | None = None


class Release(BaseModel):
    tag: str
    component: str = ""
    version: str
    date: str
    sha: str
    subject: str
    prerelease: bool
    latest: bool


class AppScreen(BaseModel):
    detail: AppDetail
    gitflow: GitflowReport
    commits: list[Commit]
    branches: list[Branch]
    tags: list[str]
    releases: list[Release]
    manifest: AppConfigBody
    changes: Changes
    hosts: list[HostRow]
    rules: GitflowRules
