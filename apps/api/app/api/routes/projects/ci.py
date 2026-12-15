"""The CI of an app inside a project: which runner it reads, the runs imported from it, and its pipelines read live — runs, stages, logs, tests and artifacts — for any member who can read the app."""

import re
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from action_platform.core.exception import ActionPlatformError
from app.api.dependencies import (
    CallerDep,
    CiActivityDep,
    CiDep,
    IntegrationsDep,
    OrgDep,
    PipelinesDep,
    ProjectDirectoryDep,
    app_of,
    project_of,
)
from app.api.dependencies.briefs import brief_answer
from app.core.errors import Invalid, ServiceError
from app.schemas import ci as schemas
from app.services.ci.prompt import CiFixPrompt

router = APIRouter(prefix="/api/v1", tags=["management"])

UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")


def attachment(name: str) -> dict[str, str]:
    safe = UNSAFE.sub("-", name).strip("-.") or "download"

    return {
        "content-disposition": f'attachment; filename="{safe}"',
        "cache-control": "no-store",
    }


@router.get("/projects/{project_id}/apps/{app_id}/ci")
def ci_runs(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    ci: CiDep,
    page: int = 1,
    per: int = 10,
    ref: list[str] | None = Query(default=None),
    sha: list[str] | None = Query(default=None),
    source: str | None = None,
) -> schemas.CiRuns:
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)

    return ci.page(org.id, app, page, per, refs=ref, shas=sha, source=source)


@router.put("/projects/{project_id}/apps/{app_id}/ci")
def link_ci(
    project_id: str,
    app_id: str,
    body: schemas.CiLinkRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    ci: CiDep,
    integrations: IntegrationsDep,
) -> schemas.CiLink:
    project = project_of(writes, caller, org, project_id, "app.release")
    app = app_of(writes, caller, project, app_id)

    if body.ci_host_id and integrations.ci_host(org.id, body.ci_host_id) is None:
        raise HTTPException(404, "ci host not found")

    writes.set_app_ci(app, body.ci_host_id or None, body.job)

    return ci.link(org.id, app)


@router.post("/projects/{project_id}/apps/{app_id}/ci/sync")
def sync_ci(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    ci: CiDep,
    page: int = 1,
    per: int = 10,
    source: str | None = None,
) -> schemas.CiRuns:
    project = project_of(writes, caller, org, project_id, "app.sync")
    app = app_of(writes, caller, project, app_id)

    try:
        ci.sync(org.id, app)
        error = None
    except ActionPlatformError as e:
        error = str(e)

    return ci.page(org.id, app, page, per, error, source=source)


@router.post("/projects/{project_id}/apps/{app_id}/ci/run", status_code=202)
def start_ci(
    project_id: str,
    app_id: str,
    body: schemas.CiStartRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    ci: CiDep,
) -> schemas.CiStarted:
    project = project_of(writes, caller, org, project_id, "app.flow")
    app = app_of(writes, caller, project, app_id)

    if not body.ref.strip():
        raise Invalid("a run starts on a branch or tag: ref is required")

    releases, _ = caller.may(project, "app.release")

    try:
        return schemas.CiStarted(**ci.start(org.id, app, body.ref.strip(), releases))
    except ServiceError:
        raise
    except ActionPlatformError as e:
        raise Invalid(str(e)) from e


@router.get("/projects/{project_id}/apps/{app_id}/ci/runs")
def pipeline_runs(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    pipelines: PipelinesDep,
    job: str | None = None,
    status: str | None = None,
    limit: int = 50,
    page: int | None = None,
    per: int = 10,
) -> schemas.CiPipelines:
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)

    return pipelines.runs(org.id, app, job, status or None, limit, page, per)


@router.get("/projects/{project_id}/apps/{app_id}/ci/queue")
def pipeline_queue(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    activity: CiActivityDep,
) -> schemas.CiHostActivity:
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)

    return activity.of_app(
        org.id, app, lambda other, project: caller.reaches(project, other.id)
    )


@router.get("/projects/{project_id}/apps/{app_id}/ci/deploy-runs")
def deploy_runs(
    project_id: str,
    app_id: str,
    version: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    pipelines: PipelinesDep,
    stage: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    url: list[str] = Query(default=[]),
) -> schemas.CiDeployRuns:
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)

    return pipelines.deploy_runs(org.id, app, stage, version, since, until, url)


@router.get("/projects/{project_id}/apps/{app_id}/ci/checks")
def pipeline_checks(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    pipelines: PipelinesDep,
    ref: str | None = None,
) -> schemas.CiChecks:
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)

    return pipelines.checks(org.id, app, ref)


@router.get("/projects/{project_id}/apps/{app_id}/ci/runs/{number}")
def pipeline_run(
    project_id: str,
    app_id: str,
    number: int,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    pipelines: PipelinesDep,
    job: str = "",
) -> schemas.CiRunDetail:
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)

    return pipelines.run(org.id, app, job, number)


@router.post(
    "/projects/{project_id}/apps/{app_id}/ci/runs/{number}/cancel", status_code=202
)
def cancel_pipeline_run(
    project_id: str,
    app_id: str,
    number: int,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    pipelines: PipelinesDep,
    job: str = "",
) -> schemas.CiRunAction:
    project = project_of(writes, caller, org, project_id, "app.flow")
    app = app_of(writes, caller, project, app_id)

    return pipelines.cancel(org.id, app, job, number)


@router.post(
    "/projects/{project_id}/apps/{app_id}/ci/runs/{number}/retry", status_code=202
)
def retry_pipeline_run(
    project_id: str,
    app_id: str,
    number: int,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    pipelines: PipelinesDep,
    job: str = "",
) -> schemas.CiRunAction:
    project = project_of(writes, caller, org, project_id, "app.flow")
    app = app_of(writes, caller, project, app_id)
    releases, _ = caller.may(project, "app.release")

    return pipelines.retry(org.id, app, job, number, releases)


@router.get("/projects/{project_id}/apps/{app_id}/ci/runs/{number}/log")
def pipeline_log(
    project_id: str,
    app_id: str,
    number: int,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    pipelines: PipelinesDep,
    job: str = "",
    start: int = 0,
    node: str | None = None,
    tail: bool = False,
    before: int | None = None,
    limit: int | None = None,
) -> schemas.CiLogChunk:
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)

    return pipelines.log(org.id, app, job, number, start, node, tail, before, limit)


@router.get(
    "/projects/{project_id}/apps/{app_id}/ci/runs/{number}/prompt",
    response_model=schemas.CiFixPromptView,
    responses={200: {"content": {"text/markdown": {}}}},
)
def pipeline_fix_prompt(
    project_id: str,
    app_id: str,
    number: int,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    pipelines: PipelinesDep,
    job: str = "",
):
    """A self-contained Markdown brief a coding agent follows to fix one failed run: text/markdown, or `{markdown}` when the caller accepts JSON."""
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)
    markdown = CiFixPrompt(pipelines).build(org.id, app, job, number)

    return brief_answer(request, markdown, schemas.CiFixPromptView)


@router.get(
    "/projects/{project_id}/apps/{app_id}/ci/runs/{number}/log/download",
    response_class=StreamingResponse,
)
def pipeline_log_download(
    project_id: str,
    app_id: str,
    number: int,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    pipelines: PipelinesDep,
    job: str = "",
) -> StreamingResponse:
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)
    body = pipelines.log_download(org.id, app, job, number)

    return StreamingResponse(
        body,
        media_type="text/plain; charset=utf-8",
        headers=attachment(f"{job or app.name}-{number}.log"),
    )


@router.get("/projects/{project_id}/apps/{app_id}/ci/runs/{number}/tests")
def pipeline_tests(
    project_id: str,
    app_id: str,
    number: int,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    pipelines: PipelinesDep,
    job: str = "",
) -> schemas.CiTests:
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)

    return pipelines.tests(org.id, app, job, number)


@router.get("/projects/{project_id}/apps/{app_id}/ci/runs/{number}/artifacts")
def pipeline_artifacts(
    project_id: str,
    app_id: str,
    number: int,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    pipelines: PipelinesDep,
    job: str = "",
) -> schemas.CiArtifacts:
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)

    return pipelines.artifacts(org.id, app, job, number)


@router.get(
    "/projects/{project_id}/apps/{app_id}/ci/runs/{number}/artifacts/download",
    response_class=StreamingResponse,
)
def pipeline_artifact(
    project_id: str,
    app_id: str,
    number: int,
    path: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    pipelines: PipelinesDep,
    job: str = "",
) -> StreamingResponse:
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)
    listed, body = pipelines.artifact(org.id, app, job, number, path)
    return StreamingResponse(
        body,
        media_type="application/octet-stream",
        headers=attachment(listed.path.rsplit("/", 1)[-1]),
    )
