"""The teams of an organization as the listing shows them: each member with their role, and the projects the team owns that the caller reaches."""

from action_platform.core.access import ROLE_LABELS
from app.core.db.models import Project, Team, User
from app.repositories.organization import OrganizationRepository
from app.repositories.pagination import paginate
from app.schemas import common, organization as schemas
from app.schemas.common import Page
from app.schemas.refs import OrganizationRef
from app.services.access.caller import Caller
from app.services.organization.emails import EmailReach


class TeamView:
    def __init__(self, directory: OrganizationRepository) -> None:
        self.directory = directory

    def rows(
        self, caller: Caller, org: OrganizationRef, page: int | None, per: int
    ) -> Page[schemas.TeamRow]:
        """Page `page` of the teams, by name; four queries whatever the number of teams."""
        found: Page[Team] = paginate(
            self.directory.db, self.directory.teams_listing(org.id), page, per
        )
        ids = [t.id for t in found.items]
        rosters = self.directory.rosters_of(ids)
        projects = self.directory.projects_by_team(ids)
        reach = EmailReach.of(caller, org, self.directory.seats_of(org.id))

        return found.map(
            lambda t: self._row(
                caller, reach, t, rosters.get(t.id, []), projects.get(t.id, [])
            )
        )

    @staticmethod
    def _row(
        caller: Caller,
        reach: EmailReach,
        team: Team,
        roster: list[tuple[User, str]],
        projects: list[Project],
    ) -> schemas.TeamRow:
        return schemas.TeamRow(
            id=team.id,
            name=team.name,
            slug=team.slug,
            description=team.description,
            oncall=team.oncall,
            support_name=team.support_name,
            support_url=team.support_url,
            members=[
                schemas.TeamMemberRow(
                    userId=u.id,
                    name=u.name,
                    email=reach.email(u),
                    role=role,
                    role_label=ROLE_LABELS.get(role, role),
                )
                for u, role in roster
            ],
            projects=[
                common.Named(id=p.id, name=p.name)
                for p in projects
                if caller.reaches(p)
            ],
        )
