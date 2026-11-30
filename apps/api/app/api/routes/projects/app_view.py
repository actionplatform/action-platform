"""One app screen in one call: what its snapshot holds, its pending edits, the organization's code hosts and the git-flow rules."""

from fastapi import APIRouter

from app.api.dependencies import (
    CallerDep,
    ConfigurationDep,
    IntegrationsDep,
    OrgDep,
    ProjectDirectoryDep,
    SnapshotDep,
    app_of,
    host_row,
    project_of,
)
from app.schemas.apps import AppScreen
from app.services.templates import CatalogService

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.get("/projects/{project_id}/apps/{app_id}/view")
def app_view(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    snapshot: SnapshotDep,
    config: ConfigurationDep,
    integrations: IntegrationsDep,
    commits: int = 50,
) -> AppScreen:
    """Detail, git-flow report, the last `commits` commits, branches, tags, versions, manifest and pending edits of the app, read from one snapshot, with the organization's code hosts and the git-flow rules."""
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)

    return AppScreen(
        **snapshot.view(app.registry_id, commits),
        changes=config.changes(app.registry_id),
        hosts=[host_row(h) for h in integrations.hosts_of(org.id)],
        rules=CatalogService().gitflow_rules(),
    )
