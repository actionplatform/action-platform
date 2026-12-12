from fastapi import APIRouter, Depends

from app.api.dependencies import (
    CallerDep,
    CommitsDep,
    ConfigGuardDep,
    ConfigurationDep,
    SnapshotDep,
    legacy_surface,
)
from app.modules.services.api import AppServicesDep
from app.schemas.configuration import (
    AppConfigBody,
    Changes,
    CloudRequest,
    CommitRequest,
    CommitResult,
    ServiceRequest,
)
from app.schemas.projects import Installed, InstallSpec

router = APIRouter(
    prefix="/api/apps",
    tags=["configuration"],
    deprecated=True,
    dependencies=[Depends(legacy_surface)],
)


@router.get("/{id}/manifest")
def read_manifest(
    id: str,
    snapshot: SnapshotDep,
) -> AppConfigBody:
    return AppConfigBody.model_validate(snapshot.manifest(id))


@router.put("/{id}/manifest")
def write_manifest(
    id: str,
    body: AppConfigBody,
    config: ConfigurationDep,
    snapshot: SnapshotDep,
) -> AppConfigBody:
    result = config.write_manifest(id, body.content)
    snapshot.take(id)

    return AppConfigBody.model_validate(result)


@router.post("/{id}/manifest/export")
def export_manifest(
    id: str,
    config: ConfigurationDep,
    snapshot: SnapshotDep,
) -> AppConfigBody:
    result = config.export_manifest(id)
    snapshot.take(id)

    return AppConfigBody.model_validate(result)


@router.put("/{id}/cloud")
@router.post("/{id}/cloud", include_in_schema=False)
def set_cloud(
    id: str,
    body: CloudRequest,
    config: ConfigurationDep,
    snapshot: SnapshotDep,
) -> dict:
    result = config.set_cloud(id, body.target, body.source)
    snapshot.take(id)

    return result


@router.post("/{id}/services", status_code=201)
def add_service(
    id: str,
    body: ServiceRequest,
    config: ConfigurationDep,
    snapshot: SnapshotDep,
    guard: ConfigGuardDep,
    services: AppServicesDep,
    caller: CallerDep,
) -> dict:
    """Apply a service's template, or record a service the platform runs (secrets) and enable it on the app."""
    result = config.add_service(id, body.name, body.provider, body.source, guard)
    snapshot.take(id)
    services.adopt(id, body.name, result["provider"], caller.user.id)

    return result


@router.get("/{id}/changes")
def changes(
    id: str,
    config: ConfigurationDep,
) -> Changes:
    return Changes.model_validate(config.changes(id))


@router.post("/{id}/install", status_code=201)
def install_platform(
    id: str,
    config: ConfigurationDep,
    snapshot: SnapshotDep,
    guard: ConfigGuardDep,
    body: InstallSpec | None = None,
) -> Installed:
    spec = body or InstallSpec()

    result = config.install_platform(id, spec.type, spec.language, spec.ci, guard)
    snapshot.take(id)

    return Installed.model_validate(result)


@router.post("/{id}/discard")
def discard(
    id: str,
    config: ConfigurationDep,
    snapshot: SnapshotDep,
) -> Changes:
    result = config.discard(id)
    snapshot.take(id)

    return Changes.model_validate(result)


@router.post("/{id}/commit", status_code=201)
def commit(
    id: str,
    body: CommitRequest,
    commits: CommitsDep,
) -> CommitResult:
    return CommitResult.model_validate(commits.commit(id, body))
