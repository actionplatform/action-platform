"""The logs, traces, alerts and metrics of an app in one scope, read through what its deploy targets resolve; an app nothing reads answers that plainly."""

from dataclasses import asdict

from fastapi import APIRouter, HTTPException

from action_platform.core.observe import (
    NoObserveSource,
    ObserveError,
    ObserveQuery,
    metric_of,
)
from app.api.dependencies import (
    CallerDep,
    DeploymentsOfDep,
    OrgDep,
    ProjectDirectoryDep,
    app_of,
    project_of,
)
from app.schemas import observe as schemas

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.get("/projects/{project_id}/apps/{app_id}/observe/{signal}")
def observe(
    project_id: str,
    app_id: str,
    signal: schemas.Signal,
    scope: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    deployments: DeploymentsOfDep,
    since: int | None = None,
    limit: int | None = None,
    filter: str | None = None,
    after: int | None = None,
    metric: str | None = None,
) -> schemas.ObserveView:
    """`signal` (logs, traces, alerts or metrics) of the app in `scope`: the last `since` minutes (at most 1440, a day), at most `limit` items per target (at most 500), matching `filter`, newer than `after` (epoch milliseconds) for a tail; `metric` (cpu, memory, requests, errors or latency) is required for metrics; a missing or unknown one is refused with 422. `available` is false, with the reason, when nothing reads the signal for this app."""
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)
    query = ObserveQuery.bounded(since, limit, filter, after, metric)

    if signal == "metrics":
        try:
            metric_of(query.metric)
        except ObserveError as e:
            raise HTTPException(422, str(e)) from e

    limits = schemas.ObserveLimits(since_minutes=query.since_minutes, limit=query.limit)

    try:
        found = deployments(app.registry_id).observe(
            app.registry_id, signal, query, scope
        )
    except NoObserveSource as e:
        return schemas.ObserveView(
            signal=signal,
            scope=scope,
            available=False,
            detail=str(e),
            observations=[],
            limits=limits,
        )

    return schemas.ObserveView(
        signal=signal,
        scope=scope,
        available=True,
        observations=[
            schemas.ObservationView(
                target=o.target,
                scope=o.scope,
                items=[asdict(item) for item in o.items],
            )
            for o in found
        ],
        limits=limits,
    )
