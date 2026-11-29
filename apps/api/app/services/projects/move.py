"""Moving apps between projects of one organization: only the app's project changes; its id, history and settings stay."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass

from app.core.db.models import App, Job, Organization, Project
from app.core.errors import Forbidden, Invalid, NotFound
from app.core.shared import people
from app.core.shared.clock import now
from app.repositories.projects import ProjectsRepository
from app.services.access.caller import Caller

AUDIT_KIND = "move"
PERMISSION = "project.manage"


@dataclass
class Move:
    app: App
    source: Project
    target: Project

    @property
    def moves(self) -> bool:
        return self.source.id != self.target.id


class AppMover:
    def __init__(self, writes: ProjectsRepository) -> None:
        self.writes = writes

    def plan(
        self,
        caller: Caller,
        refs: list[str],
        project: str,
        requested: Organization | None,
    ) -> tuple[Organization, Project, list[Move]]:
        """Each app the caller may take out of its project into `project` (id or slug), all in one organization; 404 for what the caller does not see, 403 without project.manage on both ends."""
        refs = [r.strip() for r in refs if r and r.strip()]

        if not refs:
            raise Invalid("name at least one app to move")

        if not project.strip():
            raise Invalid("project is required")

        if caller.project_id or caller.app_id:
            raise Forbidden("a token limited to a project or app cannot move apps")

        found = [self._app(caller, ref, requested) for ref in dict.fromkeys(refs)]
        organizations = {source.organization_id for _, source in found}

        if len(organizations) > 1:
            raise Invalid(
                "the apps belong to different organizations: an app moves only between projects of its own organization"
            )

        organization = caller.member_of(organizations.pop())

        if organization is None:
            raise NotFound("app not found")

        target = self._target(caller, organization, project.strip())
        self._may(caller, target)

        for _, source in found:
            self._may(caller, source)

        return (
            organization,
            target,
            [Move(app, source, target) for app, source in found],
        )

    def apply(
        self, organization: Organization, caller: Caller, moves: list[Move]
    ) -> None:
        for move in moves:
            if not move.moves:
                continue

            source = move.source
            self.writes.move_app(move.app, move.target)
            moment = now()
            self.writes.db.add(
                Job(
                    id=str(uuid.uuid4()),
                    kind=AUDIT_KIND,
                    status="done",
                    organization_id=organization.id,
                    app_id=move.app.id,
                    payload=json.dumps(
                        {
                            "path": f"apps/{move.app.registry_id}/move",
                            "method": "POST",
                            "body": {
                                "actor": people.label(caller.user),
                                "from_project": {"id": source.id, "name": source.name},
                                "to_project": {
                                    "id": move.target.id,
                                    "name": move.target.name,
                                },
                            },
                            "registry_id": move.app.registry_id,
                            "organization_id": organization.id,
                            "app_id": move.app.id,
                            "user_id": caller.user.id,
                        }
                    ),
                    result=json.dumps({"moved": True}),
                    run_after=moment,
                    finished_at=moment,
                    created_at=moment,
                    updated_at=moment,
                )
            )

        self.writes.db.flush()

    def _app(
        self, caller: Caller, ref: str, requested: Organization | None
    ) -> tuple[App, Project]:
        found = self.writes.app_by_registry_id(ref) or self.writes.app_by_id(ref)

        if found is None:
            raise NotFound(f"app not found: {ref}")

        app, project = found
        organization = caller.member_of(project.organization_id)

        if (
            organization is None
            or (caller.organization and caller.organization.id != organization.id)
            or (requested is not None and requested.id != organization.id)
            or not caller.reaches(project, app.id)
        ):
            raise NotFound(f"app not found: {ref}")

        return app, project

    def _target(self, caller: Caller, organization: Organization, ref: str) -> Project:
        candidates = [
            p
            for p in self.writes.project_by_ref(organization.id, ref)
            if caller.reaches(p)
        ]
        exact = [p for p in candidates if p.id == ref]

        if exact:
            return exact[0]

        if len(candidates) > 1:
            raise Invalid(f"more than one project is called {ref!r}: name it by id")

        if candidates:
            return candidates[0]

        elsewhere = any(
            p
            for other, _ in caller.organizations
            if other.id != organization.id
            for p in self.writes.project_by_ref(other.id, ref)
            if caller.reaches(p)
        )

        if elsewhere:
            raise Invalid(
                f"project {ref!r} is in another organization: an app moves only between projects of its own organization ({organization.slug})"
            )

        raise NotFound(f"project not found: {ref}")

    @staticmethod
    def _may(caller: Caller, project: Project) -> None:
        ok, why = caller.may(project, PERMISSION)

        if not ok:
            raise Forbidden(f"{why} on project {project.name}")
