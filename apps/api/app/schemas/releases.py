from __future__ import annotations

from pydantic import BaseModel

from app.schemas.common import SourceCredentials


class ReleaseRequest(BaseModel):
    level: str = "patch"
    dry_run: bool = True
    branch: str | None = None
    component: str | None = None
    name: str | None = None
    notes: str | None = None
    latest: bool = True
    credentials: SourceCredentials | None = None


class NextVersion(BaseModel):
    current: str
    next: str
    branch: str
    prerelease: bool


class ReleasePreview(BaseModel):
    current: str
    next: str
    changelog: str
    branch: str
    prerelease: bool
    dry_run: bool
    steps: list[str] = []
    pull_request: str | None = None
