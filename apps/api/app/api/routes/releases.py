"""App › Releases: cut a release, preview the next version."""

from fastapi import APIRouter, Depends

from app.api.dependencies import (
    ReleasesDep,
    legacy_surface,
)
from app.schemas import releases as schemas

router = APIRouter(
    prefix="/api/apps",
    tags=["releases"],
    deprecated=True,
    dependencies=[Depends(legacy_surface)],
)


@router.post("/{id}/release")
def app_release(
    id: str,
    body: schemas.ReleaseRequest,
    releases: ReleasesDep,
) -> schemas.ReleasePreview:
    return schemas.ReleasePreview.model_validate(releases.release(id, body))


@router.get("/{id}/next-version")
def app_next_version(
    id: str,
    releases: ReleasesDep,
    level: str = "patch",
    branch: str | None = None,
    component: str | None = None,
) -> schemas.NextVersion:
    return schemas.NextVersion.model_validate(
        releases.next_version(id, level, branch, component)
    )
