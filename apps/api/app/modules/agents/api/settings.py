"""A project's agent session settings: who sees its sessions. Reading takes access to the project; changing takes `project.manage`."""

from fastapi import APIRouter

from app.api.dependencies import CallerDep, OrgDep, ProjectDirectoryDep, project_of
from app.modules.agents.api.dependencies import SettingsDep
from app.modules.agents.schemas import AgentSettings

router = APIRouter(prefix="/api/v1", tags=["management"])

PATH = "/projects/{project_id}/agent-sessions/settings"


@router.get(PATH)
def get_agent_settings(
    project_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    settings: SettingsDep,
) -> AgentSettings:
    """The project's settings; a project that never set them shows sessions to everyone who sees the project."""
    project = project_of(writes, caller, org, project_id)

    return settings.get(project.id)


@router.put(PATH)
def put_agent_settings(
    project_id: str,
    body: AgentSettings,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    settings: SettingsDep,
) -> AgentSettings:
    """Change who sees the project's agent sessions; the next read follows at once and the change is in the audit trail."""
    project = project_of(writes, caller, org, project_id, "project.manage")

    return settings.put(org.id, project.id, caller.user.id, body)
