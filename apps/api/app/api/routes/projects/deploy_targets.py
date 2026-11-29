"""The deploy targets of an app: where its releases go, which scopes each serves, who runs it."""

from fastapi import APIRouter, Depends, Response

from app.api.dependencies import (
    CallerDep,
    DbDep,
    OrgDep,
    ProjectsRepoDep,
    SnapshotDep,
    allowed,
    app_of,
    project_of,
)
from app.api.dependencies.services import get_config_store
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.workspace.registry import Registry
from app.repositories.workspace.source import get_registry
from app.schemas.deploy_targets import DeployTargetList, DeployTargetRequest
from app.services.deploy_targets import DeployTargetsService

router = APIRouter(prefix="/api/v1", tags=["management"])

BASE = "/projects/{project_id}/apps/{app_id}/deploy-targets"


def _service(
    db: DbDep,
    registry: Registry = Depends(get_registry),
    configs: ConfigStore = Depends(get_config_store),
) -> DeployTargetsService:
    return DeployTargetsService(registry, configs, db)


ServiceDep = Depends(_service)


@router.get(BASE)
def deploy_targets(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    service: DeployTargetsService = ServiceDep,
) -> DeployTargetList:
    project = project_of(writes, org, project_id)
    app = app_of(writes, caller, project, app_id)

    return DeployTargetList(**service.read(app, org.id))


@router.post(BASE, status_code=201)
def add_deploy_target(
    project_id: str,
    app_id: str,
    body: DeployTargetRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    snapshot: SnapshotDep,
    service: DeployTargetsService = ServiceDep,
) -> DeployTargetList:
    allowed(caller, org, "app.configure", whole_org=False)
    project = project_of(writes, org, project_id)
    app = app_of(writes, caller, project, app_id)
    service.add(app, body)
    snapshot.take(app.registry_id)

    return DeployTargetList(**service.read(app, org.id))


@router.put(BASE + "/{name:path}/overlay")
def apply_overlay(
    project_id: str,
    app_id: str,
    name: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    snapshot: SnapshotDep,
    service: DeployTargetsService = ServiceDep,
) -> DeployTargetList:
    allowed(caller, org, "app.configure", whole_org=False)
    project = project_of(writes, org, project_id)
    app = app_of(writes, caller, project, app_id)
    service.apply_overlay(app, name)
    snapshot.take(app.registry_id)

    return DeployTargetList(**service.read(app, org.id))


@router.put(BASE + "/{name:path}")
def update_deploy_target(
    project_id: str,
    app_id: str,
    name: str,
    body: DeployTargetRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    snapshot: SnapshotDep,
    service: DeployTargetsService = ServiceDep,
) -> DeployTargetList:
    allowed(caller, org, "app.configure", whole_org=False)
    project = project_of(writes, org, project_id)
    app = app_of(writes, caller, project, app_id)
    service.update(app, name, body)
    snapshot.take(app.registry_id)

    return DeployTargetList(**service.read(app, org.id))


@router.delete(BASE + "/{name:path}", status_code=204)
def remove_deploy_target(
    project_id: str,
    app_id: str,
    name: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    snapshot: SnapshotDep,
    service: DeployTargetsService = ServiceDep,
) -> Response:
    allowed(caller, org, "app.configure", whole_org=False)
    project = project_of(writes, org, project_id)
    app = app_of(writes, caller, project, app_id)
    service.remove(app, name)
    snapshot.take(app.registry_id)

    return Response(status_code=204)
