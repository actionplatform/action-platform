from __future__ import annotations

from pydantic import BaseModel, Field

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
    warnings: list[str] = []
    next_step: str | None = None


class ReleaseNotesApply(BaseModel):
    result_id: str = Field(
        min_length=1,
        max_length=64,
        description="The result_id of a finished release_notes AI job, whose notes are written",
    )
    dry_run: bool = Field(
        True, description="Answer the body without writing it; false writes it"
    )


class ReleaseNotesApplied(BaseModel):
    tag: str
    url: str | None = None
    body: str
    dry_run: bool
