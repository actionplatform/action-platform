"""The language runtime of an app: `[project] runtime`, what the repository declares and what each deploy target runs; a change of it goes through a change run."""

from fastapi import APIRouter

from app.api.dependencies import (
    CallerDep,
    ChangeRunsDep,
    DeployTargetsDep,
    OrgDep,
    ProjectDirectoryDep,
    RuntimeDep,
    app_of,
    guarded,
    permitted,
    project_of,
)
from app.core.errors import Conflict
from app.schemas import change_runs as runs, runtime as schemas
from app.services.configuration.change_flow import AUTOMATIC
from app.services.configuration.change_runs import run_view

router = APIRouter(prefix="/api/v1", tags=["management"])

BASE = "/projects/{project_id}/apps/{app_id}/runtime"


@router.get(BASE)
def runtime(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: RuntimeDep,
    targets: DeployTargetsDep,
) -> schemas.RuntimeView:
    """The app's language, `[project] runtime`, the version the head of its branch declares (.python-version, requires-python, .nvmrc, engines.node, …), each deploy target's runtimes (None: any, as Docker) with its checks — in the target's list, at or above the declared version, not close to deprecation — the runtimes a change may pick and the worst status: unset, ok, deprecating, mismatch or unsupported."""
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)

    return schemas.RuntimeView(
        **service.read(app), guarded_targets=targets.guarded_targets(app)
    )


@router.post(BASE, status_code=202)
def change_runtime(
    project_id: str,
    app_id: str,
    body: schemas.RuntimeChange,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: RuntimeDep,
    targets: DeployTargetsDep,
    runs_service: ChangeRunsDep,
) -> runs.ChangeRunView:
    """Set `[project] runtime` and start a change run on it: platform.toml and the files each deploy target pins the runtime in (a SAM template's `Runtime:`, amplify.yml's `nvm use`) go out as an issue, a branch and a pull request, merged by the run in `automatic` mode. The runtime has to be one every deploy target that lists runtimes runs. Needs app.configure and app.flow; automatic, or an app with a target serving a scope of criticality medium or above, needs app.release. Refused while a run of the app has not ended."""
    project = project_of(writes, caller, org, project_id, "app.configure")
    permitted(caller, project, "app.flow")
    app = app_of(writes, caller, project, app_id)
    mode = runs_service.mode_of(org.id, body.mode)

    if mode == AUTOMATIC:
        permitted(caller, project, "app.release")

    guarded(caller, project, targets.served_guarded(app))

    if runs_service.check(app, mode, False, None) is not None:
        raise Conflict(
            f"a change run of {app.name} has not ended: wait for it, then change the runtime"
        )

    service.change(app, body.runtime)
    row = runs_service.start(
        org.id,
        app,
        caller.user.id,
        mode,
        None,
        False,
        None,
        title=f"Set the runtime to {body.runtime}",
    )

    return runs.ChangeRunView(**run_view(row))
