"""A version upload, what publishing it answers and what an install plans."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Base64Bytes, BaseModel, Field, StringConstraints

from app.modules.hub.schemas.items import SHA256, Target, VersionView


class VersionUpload(BaseModel):
    """`content` is the package as a zip archive, base64; `sha256`, when sent, must be the archive's digest."""

    version: str = Field(min_length=1, max_length=64)
    changelog: str = Field(default="", max_length=20000)
    targets: list[Target] = Field(default_factory=list, max_length=32)
    content: Base64Bytes
    sha256: Annotated[str, StringConstraints(pattern=SHA256)] | None = None


class Published(BaseModel):
    version: VersionView
    report: dict[str, Any]


class InstallRequest(BaseModel):
    """No `version` takes the newest one not yanked."""

    target: Target
    version: str | None = Field(default=None, max_length=64)


class InstallPlan(BaseModel):
    item_id: str
    slug: str
    kind: str
    version: str
    sha256: str
    size: int
    target: str
    files: list[str]
    dry_run: bool
    install_id: str | None = None
