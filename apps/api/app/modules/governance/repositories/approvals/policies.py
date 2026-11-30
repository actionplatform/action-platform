from __future__ import annotations

import json

from sqlalchemy import delete, select
from sqlalchemy.orm import Session as DbSession

from action_platform.core.access import ADMIN_ROLES
from app.core.db.models import Member, Project, Team, TeamMember, User
from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.modules.governance.models import ApprovalPolicy, ApprovalPolicySet


class PolicyStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def policy_set(
        self, organization_id: str, project_id: str | None
    ) -> ApprovalPolicySet | None:
        query = select(ApprovalPolicySet).where(
            ApprovalPolicySet.organization_id == organization_id
        )
        query = query.where(
            ApprovalPolicySet.project_id.is_(None)
            if project_id is None
            else ApprovalPolicySet.project_id == project_id
        )

        return self.db.scalars(query.limit(1)).first()

    def overridden(self, organization_id: str) -> set[str]:
        """The projects of the organization with a policy of their own."""
        return {
            p
            for p in self.db.scalars(
                select(ApprovalPolicySet.project_id).where(
                    ApprovalPolicySet.organization_id == organization_id,
                    ApprovalPolicySet.project_id.is_not(None),
                )
            )
            if p
        }

    def rows(self, set_id: str) -> dict[str, ApprovalPolicy]:
        return {
            row.action: row
            for row in self.db.scalars(
                select(ApprovalPolicy).where(ApprovalPolicy.set_id == set_id)
            )
        }

    def save(
        self,
        organization_id: str,
        project_id: str | None,
        rules: dict[str, bool],
        actions: dict[str, dict],
        user_id: str | None,
    ) -> ApprovalPolicySet:
        found = self.policy_set(organization_id, project_id)

        if found is None:
            found = ApprovalPolicySet(
                id=new_id(), organization_id=organization_id, project_id=project_id
            )
            self.db.add(found)

        found.email_approvers = rules["email_approvers"]
        found.no_self_approval = rules["no_self_approval"]
        found.updated_by = user_id
        found.updated_at = now()
        self.db.flush()
        current = self.rows(found.id)

        for action, values in actions.items():
            row = current.get(action)

            if row is None:
                row = ApprovalPolicy(id=new_id(), set_id=found.id, action=action)
                self.db.add(row)

            row.enabled = bool(values["enabled"])
            row.required = int(values["required"])
            row.roles = json.dumps(list(values["roles"]))
            row.member_ids = json.dumps(list(values["member_ids"]))
            row.expires_hours = values.get("expires_hours")

        self.db.flush()

        return found

    def drop(self, organization_id: str, project_id: str) -> bool:
        found = self.policy_set(organization_id, project_id)

        if found is None:
            return False

        self.db.execute(delete(ApprovalPolicy).where(ApprovalPolicy.set_id == found.id))
        self.db.delete(found)
        self.db.flush()

        return True

    @staticmethod
    def listed(value: str | None) -> list[str]:
        try:
            found = json.loads(value or "[]")
        except ValueError:
            return []

        return [str(v) for v in found] if isinstance(found, list) else []


class PeopleReads:
    """Who can be an approver: the team owning a project with each member's role, the organization's owners and admins, its members."""

    def __init__(self, db: DbSession) -> None:
        self.db = db

    def project(self, project_id: str) -> Project | None:
        return self.db.get(Project, project_id)

    def projects_of(self, organization_id: str) -> list[Project]:
        return list(
            self.db.scalars(
                select(Project)
                .where(Project.organization_id == organization_id)
                .order_by(Project.name)
            )
        )

    def team(self, team_id: str) -> Team | None:
        return self.db.get(Team, team_id)

    def roster(self, team_id: str) -> list[tuple[User, str]]:
        return [
            (user, role)
            for user, role in self.db.execute(
                select(User, TeamMember.role)
                .join(TeamMember, TeamMember.user_id == User.id)
                .where(TeamMember.team_id == team_id)
                .order_by(User.name, User.id)
            )
        ]

    def admins(self, organization_id: str) -> list[tuple[User, str]]:
        return [
            (user, role)
            for user, role in self.db.execute(
                select(User, Member.role)
                .join(Member, Member.user_id == User.id)
                .where(
                    Member.organization_id == organization_id,
                    Member.role.in_(ADMIN_ROLES),
                )
                .order_by(User.name, User.id)
            )
        ]

    def members(self, organization_id: str, user_ids: list[str]) -> set[str]:
        if not user_ids:
            return set()

        return set(
            self.db.scalars(
                select(Member.user_id).where(
                    Member.organization_id == organization_id,
                    Member.user_id.in_(user_ids),
                )
            )
        )

    def users(self, user_ids: set[str]) -> dict[str, User]:
        if not user_ids:
            return {}

        return {
            u.id: u for u in self.db.scalars(select(User).where(User.id.in_(user_ids)))
        }
