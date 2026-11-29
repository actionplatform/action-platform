"""What the platform offers — project types, clouds, services — and its version."""

from __future__ import annotations

from pydantic import BaseModel, Field

from action_platform.remote.schemas.base import Open


class MatrixProject(BaseModel):
    type: str
    stack: str | None = None
    template: str
    default: bool = False
    description: str = ""


class MatrixType(BaseModel):
    id: str
    label: str = ""
    description: str = ""
    scope_kind: str = "web"


class MatrixCloud(BaseModel):
    name: str
    types: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    excludes: dict[str, str] = Field(default_factory=dict)
    description: str = ""


class MatrixService(BaseModel):
    name: str
    providers: list[str] = Field(default_factory=list)
    description: str = ""


class Matrix(Open):
    types: list[MatrixType] = Field(default_factory=list)
    projects: list[MatrixProject]
    clouds: list[MatrixCloud]
    services: list[MatrixService]


class Version(Open):
    version: str
    api: str
    ready: bool = True
    database: str | None = None
