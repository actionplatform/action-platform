"""A project's live settings: whether it shares Action Studio's activity, with whom and with how much detail. Reading takes access to the project; changing takes `project.manage`."""

from fastapi import APIRouter

from app.api.dependencies import CallerDep, OrgDep, ProjectDirectoryDep, project_of
from app.modules.live.api.dependencies import SettingsDep
from app.modules.live.schemas import LiveSettings

router = APIRouter(prefix="/api/v1", tags=["live"])

PATH = "/projects/{project_id}/live/settings"


@router.get(PATH)
def get_live_settings(
    project_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    settings: SettingsDep,
) -> LiveSettings:
    """The project's settings; a project that never set them does not share."""
    project = project_of(writes, caller, org, project_id)

    return settings.get(project.id)


@router.put(PATH)
def put_live_settings(
    project_id: str,
    body: LiveSettings,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    settings: SettingsDep,
) -> LiveSettings:
    """Change the settings; the next read and every open stream follow them at once, and the change is in the audit trail."""
    project = project_of(writes, caller, org, project_id, "project.manage")

    return settings.put(org.id, project.id, caller.user.id, body)
