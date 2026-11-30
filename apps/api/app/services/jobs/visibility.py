"""Which jobs a caller may see."""

import json

from app.core.db.models import Job
from app.services.access.caller import Caller
from app.services.projects.directory import ProjectDirectory


def visible_to(caller: Caller, directory: ProjectDirectory, job: Job) -> bool:
    """A job exists for the caller when its app's or project's project does; one about neither, or about one already gone, for an owner, an admin or whoever queued it. One of no organization (the sweeps) covers every organization at once and exists for no one."""
    if not job.organization_id:
        return False

    if caller.member_of(job.organization_id) is None or not caller.acts_in(
        job.organization_id
    ):
        return False

    try:
        payload = json.loads(job.payload or "{}")
    except ValueError:
        payload = {}

    found = directory.app_by_id(job.app_id) if job.app_id else None
    project = (
        found[1]
        if found
        else directory.project(job.organization_id, payload.get("project_id") or "")
    )

    if project is not None:
        return caller.reaches(project, found[0].id if found else None)

    return caller.is_admin(job.organization_id) or (
        payload.get("user_id") == caller.user.id
        and not (caller.project_id or caller.app_id)
    )
