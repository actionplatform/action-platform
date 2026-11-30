"""Deployment strategies: which exist, which a scope's targets can run, the steps of a deployment and the controls a person applies between them."""

from typing import Any

from fastapi import APIRouter, Query, Request, Response

from action_platform.core.rollout import catalog
from app.api.dependencies import (
    CallerDep,
    DeploymentsOfDep,
    OrgDep,
    ProjectDirectoryDep,
    QueueDep,
    ScopesDep,
    app_of,
    project_of,
)
from app.core.errors import NotFound
from app.core.shared import people
from app.modules.governance.api import ApprovalRequestsDep
from app.schemas import deployments as schemas
from app.services.deployments import Rollout, traffic_for

router = APIRouter(prefix="/api/v1", tags=["management"])
APP = "/projects/{project_id}/apps/{app_id}"
DEPLOYMENT = APP + "/deployments/{deployment_id}"
QUEUED: dict[int | str, dict[str, Any]] = {
    202: {"model": schemas.DeploymentControl, "description": "a step was queued"}
}


@router.get("/deploy-strategies")
def deploy_strategies(caller: CallerDep) -> schemas.DeployStrategies:
    return schemas.DeployStrategies.model_validate(catalog())


@router.get(APP + "/scopes/{scope}/strategies")
def scope_strategies(
    project_id: str,
    app_id: str,
    scope: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    scopes: ScopesDep,
    deployments: DeploymentsOfDep,
) -> list[schemas.ScopeStrategy]:
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)

    if scope not in scopes.names(app):
        raise NotFound(f"no scope {scope!r}")

    return [
        schemas.ScopeStrategy.model_validate(row)
        for row in deployments(app.registry_id).strategies(app.registry_id, scope)
    ]


@router.get(APP + "/deployments/steps")
def steps_of_deployments(
    project_id: str,
    app_id: str,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
    deployment_id: list[str] = Query(default=[]),
) -> dict[str, list[schemas.StepRow]]:
    """The steps of several of the app's deployments at once, by deployment id."""
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)
    found = Rollout(request.app.state.db, queue).steps_of(app.id, deployment_id)

    return {
        id: [schemas.StepRow.model_validate(s, from_attributes=True) for s in steps]
        for id, steps in found.items()
    }


@router.get(DEPLOYMENT + "/steps")
def deployment_steps(
    project_id: str,
    app_id: str,
    deployment_id: str,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
) -> list[schemas.StepRow]:
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)
    _, steps = Rollout(request.app.state.db, queue).state(app.id, deployment_id)

    return [schemas.StepRow.model_validate(s, from_attributes=True) for s in steps]


@router.get(DEPLOYMENT + "/events")
def deployment_events(
    project_id: str,
    app_id: str,
    deployment_id: str,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
) -> list[schemas.DeploymentEventRow]:
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)

    return [
        schemas.DeploymentEventRow.model_validate(e, from_attributes=True)
        for e in Rollout(request.app.state.db, queue).events(app.id, deployment_id)
    ]


def _control(
    action: str,
    project_id: str,
    app_id: str,
    deployment_id: str,
    request: Request,
    response: Response,
    org: Any,
    caller: Any,
    writes: Any,
    queue: Any,
    approvals: Any,
) -> schemas.DeploymentControl:
    project = project_of(writes, caller, org, project_id, "app.release")
    app = app_of(writes, caller, project, app_id)
    rollout = Rollout(request.app.state.db, queue)
    row, steps = rollout.state(app.id, deployment_id)
    asked = approvals.for_deployment(row.job_id)
    waiting = next((s for s in steps if s.status == "waiting"), None)

    if (
        asked is not None
        and action == "promote"
        and waiting is not None
        and waiting.kind == "approval"
    ):
        decided = approvals.decide(
            asked,
            caller.user.id,
            people.label(caller.user),
            "approved",
            None,
            caller.client or ("token" if caller.token_id else "web"),
        )
        answer: dict[str, Any] = {
            "queued": decided.status == "approved",
            "live": None,
        }
    else:
        answer = rollout.control(
            app,
            org.id,
            deployment_id,
            action,
            user_id=caller.user.id,
            actor=people.label(caller.user),
        )

    if asked is not None and action == "abort":
        approvals.cancel(asked, "the deployment was aborted", people.label(caller.user))

    row, steps = rollout.state(app.id, deployment_id)

    if answer["queued"]:
        response.status_code = 202

    deployment = schemas.DeploymentRow.model_validate(row, from_attributes=True)

    with request.app.state.db.session() as db:
        traffic = traffic_for(db, row)

    if traffic is not None:
        deployment.traffic = schemas.Traffic.model_validate(traffic)

    return schemas.DeploymentControl(
        deployment=deployment,
        steps=[schemas.StepRow.model_validate(s, from_attributes=True) for s in steps],
        queued=answer["queued"],
        live=answer["live"],
    )


@router.post(DEPLOYMENT + "/promote", responses=QUEUED)
def promote_deployment(
    project_id: str,
    app_id: str,
    deployment_id: str,
    request: Request,
    response: Response,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
    approvals: ApprovalRequestsDep,
) -> schemas.DeploymentControl:
    return _control(
        "promote",
        project_id,
        app_id,
        deployment_id,
        request,
        response,
        org,
        caller,
        writes,
        queue,
        approvals,
    )


@router.post(DEPLOYMENT + "/pause", responses=QUEUED)
def pause_deployment(
    project_id: str,
    app_id: str,
    deployment_id: str,
    request: Request,
    response: Response,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
    approvals: ApprovalRequestsDep,
) -> schemas.DeploymentControl:
    return _control(
        "pause",
        project_id,
        app_id,
        deployment_id,
        request,
        response,
        org,
        caller,
        writes,
        queue,
        approvals,
    )


@router.post(DEPLOYMENT + "/resume", responses=QUEUED)
def resume_deployment(
    project_id: str,
    app_id: str,
    deployment_id: str,
    request: Request,
    response: Response,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
    approvals: ApprovalRequestsDep,
) -> schemas.DeploymentControl:
    return _control(
        "resume",
        project_id,
        app_id,
        deployment_id,
        request,
        response,
        org,
        caller,
        writes,
        queue,
        approvals,
    )


@router.post(DEPLOYMENT + "/abort", responses=QUEUED)
def abort_deployment(
    project_id: str,
    app_id: str,
    deployment_id: str,
    request: Request,
    response: Response,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
    approvals: ApprovalRequestsDep,
) -> schemas.DeploymentControl:
    return _control(
        "abort",
        project_id,
        app_id,
        deployment_id,
        request,
        response,
        org,
        caller,
        writes,
        queue,
        approvals,
    )
