"""Approval policies: the organization's, a project's override, what applies to a project, and who each action resolves to there."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.core.db import DbSession
from app.core.db.models import Project, User
from app.core.errors import Invalid, NotFound
from app.core.shared import people
from app.modules.governance.models import ApprovalPolicy, ApprovalPolicySet
from app.modules.governance.repositories.approvals import PeopleReads, PolicyStore
from app.modules.governance.services.approvals.catalog import (
    ACTION_IDS,
    ACTIONS,
    APPROVER_ROLES,
    BY_ID,
    MAX_EXPIRES_HOURS,
    MAX_REQUIRED,
)
from app.modules.governance.services.approvals.resolver import (
    Person,
    Resolution,
    Rule,
    resolve,
)

DEFAULT_RULES = {"email_approvers": True, "no_self_approval": True}
DEFAULT_ROLES = ("maintainer",)


@dataclass(frozen=True)
class Effective:
    """The policy that applies: `project`, `organization` or `default` (nothing saved), its rules and one row per action."""

    source: str
    email_approvers: bool
    no_self_approval: bool
    rows: dict[str, tuple[Rule, int | None]]
    updated_at: datetime | None = None
    updated_by: str | None = None

    def rule(self, action: str) -> Rule:
        return self.rows[action][0]

    def expires_hours(self, action: str) -> int | None:
        return self.rows[action][1]

    def snapshot(self, action: str) -> dict[str, Any]:
        rule = self.rule(action)

        return {
            "source": self.source,
            "action": action,
            "enabled": rule.enabled,
            "required": rule.required,
            "roles": list(rule.roles),
            "member_ids": list(rule.member_ids),
            "email_approvers": self.email_approvers,
            "no_self_approval": self.no_self_approval,
        }


def default_rule() -> Rule:
    return Rule(False, 1, DEFAULT_ROLES, ())


class PolicyService:
    def __init__(self, db: DbSession) -> None:
        self.db = db
        self.store = PolicyStore(db)
        self.people = PeopleReads(db)

    def effective(self, organization_id: str, project_id: str | None) -> Effective:
        """The project's own policy when it has one, else the organization's, else the defaults (nothing held); an action missing from a saved set takes its default."""
        found = (
            self.store.policy_set(organization_id, project_id) if project_id else None
        )
        source = "project"

        if found is None:
            found = self.store.policy_set(organization_id, None)
            source = "organization"

        if found is None:
            return Effective(
                "default",
                DEFAULT_RULES["email_approvers"],
                DEFAULT_RULES["no_self_approval"],
                {a: (default_rule(), None) for a in ACTION_IDS},
            )

        rows = self.store.rows(found.id)

        return Effective(
            source,
            found.email_approvers,
            found.no_self_approval,
            {a: self._row(rows.get(a)) for a in ACTION_IDS},
            found.updated_at,
            found.updated_by,
        )

    def _row(self, row: ApprovalPolicy | None) -> tuple[Rule, int | None]:
        if row is None:
            return default_rule(), None

        return (
            Rule(
                row.enabled,
                row.required,
                tuple(PolicyStore.listed(row.roles)),
                tuple(PolicyStore.listed(row.member_ids)),
            ),
            row.expires_hours,
        )

    def view(self, organization_id: str, project_id: str | None) -> dict[str, Any]:
        """The policy shown for the organization (`project_id` None) or for one project, with whether that project keeps its own."""
        policy = self.effective(organization_id, project_id)
        editor = self.people.users({policy.updated_by} if policy.updated_by else set())

        return {
            "project_id": project_id,
            "source": policy.source,
            "overridden": policy.source == "project",
            "rules": {
                "email_approvers": policy.email_approvers,
                "no_self_approval": policy.no_self_approval,
            },
            "actions": [
                {
                    "action": a.id,
                    "kind": a.kind,
                    "label": a.label,
                    "hint": a.hint,
                    "enforced": a.enforced,
                    "enabled": policy.rule(a.id).enabled,
                    "required": policy.rule(a.id).required,
                    "roles": list(policy.rule(a.id).roles),
                    "member_ids": list(policy.rule(a.id).member_ids),
                    "expires_hours": policy.expires_hours(a.id),
                    "default_expires_hours": a.expires_hours,
                }
                for a in ACTIONS
            ],
            "updated_at": policy.updated_at,
            "updated_by": people.label(editor.get(policy.updated_by or "")),
        }

    def save(
        self,
        organization_id: str,
        project: Project | None,
        rules: dict[str, bool] | None,
        actions: list[dict[str, Any]],
        user_id: str | None,
    ) -> ApprovalPolicySet:
        """Save the organization's policy, or `project`'s override; actions left out keep what applies now (an override starts from the organization's)."""
        project_id = project.id if project is not None else None
        current = self.effective(organization_id, project_id)
        merged: dict[str, dict[str, Any]] = {
            a: {
                "enabled": current.rule(a).enabled,
                "required": current.rule(a).required,
                "roles": list(current.rule(a).roles),
                "member_ids": list(current.rule(a).member_ids),
                "expires_hours": current.expires_hours(a),
            }
            for a in ACTION_IDS
        }

        for row in actions:
            action = str(row.get("action") or "")

            if action not in BY_ID:
                raise Invalid(f"no approval action {action!r}")

            merged[action] = self._checked(organization_id, project, action, row)

        return self.store.save(
            organization_id,
            project_id,
            {
                "email_approvers": current.email_approvers,
                "no_self_approval": current.no_self_approval,
                **(rules or {}),
            },
            merged,
            user_id,
        )

    def _checked(
        self,
        organization_id: str,
        project: Project | None,
        action: str,
        row: dict[str, Any],
    ) -> dict[str, Any]:
        roles = list(dict.fromkeys(row.get("roles") or []))
        member_ids = list(dict.fromkeys(row.get("member_ids") or []))
        required = int(row.get("required") or 1)
        hours = row.get("expires_hours")

        if any(r not in APPROVER_ROLES for r in roles):
            raise Invalid(f"an approver role is one of {', '.join(APPROVER_ROLES)}")

        if not 1 <= required <= MAX_REQUIRED:
            raise Invalid(f"approvals needed is between 1 and {MAX_REQUIRED}")

        if hours is not None and not 1 <= int(hours) <= MAX_EXPIRES_HOURS:
            raise Invalid(f"a request expires after 1 to {MAX_EXPIRES_HOURS} hours")

        unknown = set(member_ids) - self._eligible(organization_id, project, member_ids)

        if unknown:
            raise Invalid(
                f"not in the project's team, or only as viewer: {', '.join(sorted(unknown))}"
                if project
                else f"not a member of the organization: {', '.join(sorted(unknown))}"
            )

        return {
            "enabled": bool(row.get("enabled")),
            "required": required,
            "roles": roles,
            "member_ids": member_ids,
            "expires_hours": int(hours) if hours is not None else None,
        }

    def _eligible(
        self, organization_id: str, project: Project | None, member_ids: list[str]
    ) -> set[str]:
        if project is None:
            return self.people.members(organization_id, member_ids)

        if project.team_id is None:
            return set()

        return {
            user.id
            for user, role in self.people.roster(project.team_id)
            if role in APPROVER_ROLES
        }

    def drop(self, organization_id: str, project_id: str) -> None:
        if not self.store.drop(organization_id, project_id):
            raise NotFound("this project follows the organization's policy")

    def resolve(self, project: Project, rule: Rule) -> Resolution:
        return self.resolve_on(project.organization_id, project.team_id, rule)

    def resolve_on(
        self, organization_id: str, team: str | None, rule: Rule
    ) -> Resolution:
        """Who `rule` resolves to in `team`; with no team, the organization's owners and admins."""
        return resolve(
            rule,
            team,
            self._people(self.people.roster(team)) if team else [],
            self._people(self.people.admins(organization_id)),
        )

    @staticmethod
    def _people(rows: list[tuple[User, str]]) -> list[Person]:
        return [
            Person(user.id, people.label(user) or user.id, user.email, role)
            for user, role in rows
        ]

    def preview(self, organization_id: str, project: Project) -> dict[str, Any]:
        """Who each action resolves to today on `project`, with the warnings, and the people the web may recompute an unsaved policy from."""
        policy = self.effective(organization_id, project.id)
        team = self.people.team(project.team_id) if project.team_id else None
        roster = self._people(self.people.roster(team.id)) if team else []
        admins = self._people(self.people.admins(organization_id))
        actions = []

        for a in ACTIONS:
            rule = policy.rule(a.id)
            found = resolve(rule, team.id if team else None, roster, admins)
            sole = len(found.approvers) == 1 and policy.no_self_approval
            actions.append(
                {
                    "action": a.id,
                    "enabled": rule.enabled,
                    "required": rule.required,
                    "approvers": [x.as_dict() for x in found.approvers],
                    "count": len(found.approvers),
                    "escalated": found.escalated,
                    "text": found.text(rule.required),
                    "sole_approver": sole,
                    "warnings": [
                        {"code": w.code, "message": w.message, "role": w.role}
                        for w in found.warnings
                    ],
                }
            )

        return {
            "project_id": project.id,
            "project_name": project.name,
            "source": policy.source,
            "team": (
                {
                    "id": team.id,
                    "name": team.name,
                    "members": [
                        {"user_id": p.user_id, "name": p.name, "role": p.role}
                        for p in roster
                    ],
                }
                if team
                else None
            ),
            "escalation": [
                {"user_id": p.user_id, "name": p.name, "role": p.role} for p in admins
            ],
            "actions": actions,
        }

    def project(self, organization_id: str, project_id: str) -> Project:
        found = self.people.project(project_id)

        if found is None or found.organization_id != organization_id:
            raise NotFound("project not found")

        return found

    def projects(self, organization_id: str) -> list[Project]:
        return self.people.projects_of(organization_id)
