from __future__ import annotations

from pydantic import BaseModel

from app.schemas.common import SourceSpec


class Version(BaseModel):
    version: str
    api: str
    ready: bool = True
    database: str | None = None


class MatrixProject(BaseModel):
    type: str
    stack: str
    template: str
    default: bool
    description: str
    source: str = "official"
    plain: bool = False
    framework: str | None = None
    language: str | None = None
    icon: str | None = None
    stack_icon: str | None = None
    path: str | None = None
    url: str | None = None


class MatrixCloud(BaseModel):
    name: str
    types: list[str]
    languages: list[str]
    description: str
    source: str = "official"
    icon: str | None = None
    url: str | None = None


class MatrixService(BaseModel):
    name: str
    providers: list[str]
    description: str
    source: str = "official"
    icon: str | None = None
    url: str | None = None


class MatrixType(BaseModel):
    id: str
    label: str
    description: str = ""
    scope_kind: str = "web"


class MatrixStack(BaseModel):
    id: str
    label: str
    icon: str | None = None


class SourcesRequest(BaseModel):
    sources: list[SourceSpec] = []


class SourceStatus(BaseModel):
    name: str
    url: str
    ref: str
    ok: bool
    error: str | None = None
    projects: int = 0
    clouds: int = 0
    services: int = 0


class Matrix(BaseModel):
    projects: list[MatrixProject]
    clouds: list[MatrixCloud]
    services: list[MatrixService]
    sources: list[SourceStatus] = []
    types: list[MatrixType] = []
    stacks: list[MatrixStack] = []


class GitflowRules(BaseModel):
    kinds: list[str]
    protected: list[str]
    types: list[str]
