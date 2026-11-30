"""The projects and apps of an organization on one session, with who may give a project to a team."""

from action_platform.core.access import can
from app.core.errors import Forbidden, NotFound, Unprocessable
from app.core.shared import people
from app.repositories.projects import ProjectsRepository
from app.services.access.caller import Caller


class ProjectDirectory(ProjectsRepository):
    def user_labels(self, user_ids: set[str]) -> dict[str, str | None]:
        return {
            id: people.label(user) for id, user in self.users_by_id(user_ids).items()
        }

    def owning_team(
        self, caller: Caller, organization_id: str, team_id: str | None
    ) -> str | None:
        """The team a project is given to: any team, or none, for an owner or admin; a team the caller maintains otherwise."""
        if caller.project_id or caller.app_id:
            raise Forbidden(
                "a token limited to a project or app cannot manage projects"
            )

        team = self.team(organization_id, team_id) if team_id else None

        if team_id and team is None:
            raise NotFound("team not found")

        if caller.is_admin(organization_id):
            caller.require_org(organization_id, "project.manage")

            return team.id if team else None

        if team is None:
            raise Unprocessable("pick the team that owns the project")

        if not can(caller.teams.get(team.id), "project.manage"):
            raise Forbidden("only a maintainer of the team can give it a project")

        ok, why = caller.allows(None, "project.manage")

        if not ok:
            raise Forbidden(why)

        return team.id


__all__ = ["ProjectDirectory"]
