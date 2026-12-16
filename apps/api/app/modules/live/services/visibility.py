"""Who sees what of a project's live activity: one pure function, evaluated on every read and every streamed event, never copied into the rows."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from action_platform.core.access import ADMIN_ROLES


class Level(StrEnum):
    NONE = "none"
    STATUS = "status"
    LOGS = "logs"


@dataclass(frozen=True)
class Viewer:
    """The person reading: their role in each organization they act in, their role in each team, and the one project a token may be limited to."""

    person_id: str
    roles: Mapping[str, str] = field(default_factory=dict)
    teams: Mapping[str, str] = field(default_factory=dict)
    project_limit: str | None = None


@dataclass(frozen=True)
class ProjectFacts:
    id: str
    organization_id: str
    team_id: str | None = None


@dataclass(frozen=True)
class Sharing:
    enabled: bool = False
    audience: str = "team"
    detail: str = "status"


OFF = Sharing()


def _in_audience(
    viewer: Viewer, sharing: Sharing, team_role: str | None, person_id: str | None
) -> bool:
    if sharing.audience == "me":
        return person_id is not None and person_id == viewer.person_id

    if sharing.audience in ("team", "project"):
        return team_role is not None

    return sharing.audience == "org"


def visible(
    viewer: Viewer, project: ProjectFacts, sharing: Sharing, person_id: str | None
) -> Level:
    """How much of an activity on `project`, published by `person_id`, the viewer sees."""
    if not sharing.enabled:
        return Level.NONE

    if viewer.project_limit and viewer.project_limit != project.id:
        return Level.NONE

    role = viewer.roles.get(project.organization_id)

    if role is None:
        return Level.NONE

    detail = Level.LOGS if sharing.detail == "logs" else Level.STATUS

    if role in ADMIN_ROLES:
        return detail

    team_role = viewer.teams.get(project.team_id) if project.team_id else None

    if not _in_audience(viewer, sharing, team_role, person_id):
        return Level.NONE

    if team_role == "viewer":
        return Level.STATUS

    return detail


def reach_of(
    viewer: Viewer, project: ProjectFacts, sharing: Sharing
) -> tuple[bool, bool]:
    """(every row, only the viewer's own rows) of the project the viewer sees, asked of `visible` with someone else and with the viewer as publisher."""
    everyone = visible(viewer, project, sharing, None) is not Level.NONE
    own = visible(viewer, project, sharing, viewer.person_id) is not Level.NONE

    return everyone, own and not everyone
