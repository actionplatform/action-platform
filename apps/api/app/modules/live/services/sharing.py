"""The projects of an organization as the visibility function sees them: their facts and what each shares."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from app.core.db.models import Project
from app.modules.live.models import LiveProjectSetting
from app.modules.live.repositories import LiveStore, Reach
from app.modules.live.services.visibility import (
    OFF,
    Level,
    ProjectFacts,
    Sharing,
    Viewer,
    reach_of,
    visible,
)


def facts_of(project: Project) -> ProjectFacts:
    return ProjectFacts(project.id, project.organization_id, project.team_id)


def sharing_of(row: LiveProjectSetting | None) -> Sharing:
    if row is None:
        return OFF

    return Sharing(row.enabled, row.audience, row.detail)


@dataclass(frozen=True)
class Shared:
    project: Project
    sharing: Sharing

    def level(self, viewer: Viewer, person_id: str | None) -> Level:
        return visible(viewer, facts_of(self.project), self.sharing, person_id)


class SharingMap:
    """Each project read once with its setting, so every row of a read is judged against the same state."""

    def __init__(self, shared: dict[str, Shared]) -> None:
        self.shared = shared

    @classmethod
    def of_organization(cls, store: LiveStore, organization_id: str) -> SharingMap:
        return cls.of(store, store.projects(organization_id))

    @classmethod
    def of_projects(cls, store: LiveStore, project_ids: Collection[str]) -> SharingMap:
        return cls.of(store, list(store.projects_by_id(project_ids).values()))

    @classmethod
    def of(cls, store: LiveStore, projects: list[Project]) -> SharingMap:
        settings = store.settings([p.id for p in projects])

        return cls({p.id: Shared(p, sharing_of(settings.get(p.id))) for p in projects})

    def level(
        self, viewer: Viewer, project_id: str | None, person_id: str | None
    ) -> Level:
        found = self.shared.get(project_id or "")

        if found is None:
            return Level.NONE

        return found.level(viewer, person_id)

    def name(self, project_id: str) -> str:
        found = self.shared.get(project_id)

        return found.project.name if found is not None else ""

    def reach(self, viewer: Viewer) -> Reach:
        full: set[str] = set()
        own: set[str] = set()

        for project_id, found in self.shared.items():
            everyone, mine = reach_of(viewer, facts_of(found.project), found.sharing)

            if everyone:
                full.add(project_id)
            elif mine:
                own.add(project_id)

        return Reach(frozenset(full), frozenset(own), viewer.person_id)
