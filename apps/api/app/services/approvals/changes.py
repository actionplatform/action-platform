"""Changes the approval policy holds before they happen: who is in a team and with which role, which team owns a project. Each request keeps the value it replaces and the one it sets; on approval the change runs as it was shown."""

from __future__ import annotations

from typing import Any

from app.core.db.models import ApprovalRequest
from app.core.errors import Invalid, NotFound
from app.core.shared import people
from app.repositories.approvals import RequestStore
from app.repositories.organization import OrganizationRepository
from app.repositories.projects import ProjectsRepository
from app.services.approvals.basis import current
from app.services.approvals.requests import ApprovalRequests, Held, Requester
from app.services.jobs.kinds import Kind

TEAM = "team_membership"


class HeldChanges:
    def __init__(self, requests: ApprovalRequests) -> None:
        self.requests = requests
        self.database = requests.database

    def team_member(
        self,
        organization_id: str,
        team_id: str,
        user_id: str,
        role: str | None,
        requester: Requester,
        seated: bool = False,
    ) -> ApprovalRequest | None:
        """Hold adding `user_id` to the team with `role`, changing their role (`seated`: only theirs), or (`role` None) removing them, when the organization's policy holds team membership changes; None when it does not, or when nothing would change."""
        if not self.requests.holds(organization_id, None, TEAM):
            return None

        with self.database.session() as db:
            store = RequestStore(db)
            team = store.team(organization_id, team_id)
            user = store.user(user_id)

            if team is None:
                raise NotFound("team not found")

            if user is None:
                raise NotFound("member not found")

            before = store.team_role(team_id, user_id)
            team_name, user_name = team.name, people.label(user) or user.id

        if seated and before is None:
            raise Invalid("not a member of the team")

        if before == role:
            return None

        if role is None:
            op, verb = "team.remove", f"Remove {user_name} from {team_name}"
        elif before is None:
            op, verb = "team.add", f"Add {user_name} to {team_name} as {role}"
        else:
            op, verb = "team.role", f"{user_name} in {team_name}: {before} → {role}"

        change = {"op": op, "team_id": team_id, "user_id": user_id, "role": role}

        return self.requests.hold(
            Held(
                TEAM,
                organization_id,
                verb,
                self._run(organization_id, change),
                {
                    "change": op,
                    "team": {"id": team_id, "name": team_name},
                    "member": {"id": user_id, "name": user_name},
                    "before": before,
                    "after": role,
                },
                team_id=team_id,
            ),
            requester,
        )

    def project_team(
        self,
        organization_id: str,
        project_id: str,
        team_id: str | None,
        requester: Requester,
    ) -> ApprovalRequest | None:
        """Hold giving the project to `team_id` (None: to no team) when the project's policy holds team membership changes; its current team approves, or the organization's owners and admins when it has none."""
        with self.database.session() as db:
            store = RequestStore(db)
            project = store.project(project_id)

            if project is None or project.organization_id != organization_id:
                raise NotFound("project not found")

            team = store.team(organization_id, team_id)

            if team_id and team is None:
                raise NotFound("team not found")

            before = project.team_id
            old = store.team(organization_id, before)
            names = {
                "project": project.name,
                "before": old.name if old is not None else None,
                "after": team.name if team is not None else None,
            }

        if before == (team_id or None) or not self.requests.holds(
            organization_id, project_id, TEAM
        ):
            return None

        change = {"op": "project.team", "project_id": project_id, "team_id": team_id}

        return self.requests.hold(
            Held(
                TEAM,
                organization_id,
                f"{names['project']}: owned by {names['after'] or 'no team'}",
                self._run(organization_id, change),
                {
                    "change": "project.team",
                    "project": {"id": project_id, "name": names["project"]},
                    "before": before,
                    "after": team_id or None,
                    "before_name": names["before"],
                    "after_name": names["after"],
                },
                project_id=project_id,
            ),
            requester,
        )

    @staticmethod
    def _run(organization_id: str, change: dict[str, Any]) -> dict[str, Any]:
        return {
            "kind": Kind.APPROVAL_RUN,
            "payload": {"organization_id": organization_id, "change": change},
        }


class ChangeRunner:
    """Runs the change an approved request holds, exactly as it was shown."""

    def __init__(self, database: Any) -> None:
        self.database = database

    def apply(self, organization_id: str, change: dict[str, Any]) -> dict[str, Any]:
        op = change.get("op")

        with self.database.session() as db:
            teams = OrganizationRepository(db)

            if op in ("team.add", "team.role"):
                teams.add_team_member(
                    organization_id,
                    change["team_id"],
                    change["user_id"],
                    change["role"],
                )
            elif op == "team.remove":
                teams.remove_team_member(
                    organization_id, change["team_id"], change["user_id"]
                )
            elif op == "project.team":
                ProjectsRepository(db).assign_project_team(
                    organization_id, change["project_id"], change["team_id"]
                )
            else:
                raise Invalid(f"no change {op!r} to run")

            now = current(RequestStore(db), change)

        return {"change": op, "now": now}
