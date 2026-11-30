"""Approval policies: the organization's, a project's override, what applies to a project, and who each action resolves to there."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.core.db import DbSession
from app.core.db.models import Project, User
from app.core.errors import Invalid, NotFound, Unprocessable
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
    criticalities_of,
    default_hours,
    expires_hours,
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
    """The policy that applies: `project`, `organization` or `default` (nothing saved), its rules and one row per action. A project's override is merged with the organization's policy, the stricter value of each field winning: `limits` holds every expiry a request must respect."""

    source: str
    email_approvers: bool
    no_self_approval: bool
    rows: dict[str, tuple[Rule, int | None]]
    updated_at: datetime | None = None
    updated_by: str | None = None
    limits: dict[str, tuple[int | None, ...]] = field(default_factory=dict)

    def rule(self, action: str) -> Rule:
        return self.rows[action][0]

    def expires_hours(self, action: str) -> int | None:
        """The expiry shown for `action`: the one layer's choice, or of the merged layers the shortest, an empty one counting as the action's shortest default; None when that is the default."""
        layers = self.expiries(action)

        if len(layers) == 1 or all(h is None for h in layers):
            return layers[0]

        floor = min(default_hours(action, c) for c in criticalities_of(action))
        best = min(h or floor for h in layers)

        return None if best == floor and None in layers else best

    def expiries(self, action: str) -> tuple[int | None, ...]:
        return self.limits.get(action) or (self.rows[action][1],)

    def snapshot(self, action: str) -> dict[str, Any]:
        rule = self.rule(action)
        found = {
            "source": self.source,
            "action": action,
            "enabled": rule.enabled,
            "required": rule.required,
            "roles": list(rule.roles),
            "member_ids": list(rule.member_ids),
            "email_approvers": self.email_approvers,
            "no_self_approval": self.no_self_approval,
        }

        if rule.within is not None:
            found["organization"] = {
                "roles": list(rule.within.roles),
                "member_ids": list(rule.within.member_ids),
            }

        return found


def merged(organization: Effective, own: Effective) -> Effective:
    """A project's override over the organization's policy, the stricter value of each field winning: an action on in either is on, the higher number of approvals, both expiries, either rule; approvers are the override's that the organization's row also resolves to, or the organization's alone when the override leaves the action off."""
    rows: dict[str, tuple[Rule, int | None]] = {}
    limits: dict[str, tuple[int | None, ...]] = {}

    for action in ACTION_IDS:
        org, org_hours = organization.rows[action]
        mine, my_hours = own.rows[action]

        if not org.enabled:
            rows[action], limits[action] = (mine, my_hours), (my_hours,)
        elif not mine.enabled:
            rows[action], limits[action] = (org, org_hours), (org_hours,)
        else:
            rows[action] = (
                Rule(
                    True,
                    max(org.required, mine.required),
                    mine.roles,
                    mine.member_ids,
                    org,
                ),
                my_hours,
            )
            limits[action] = (my_hours, org_hours)

    return Effective(
        "project",
        organization.email_approvers or own.email_approvers,
        organization.no_self_approval or own.no_self_approval,
        rows,
        own.updated_at,
        own.updated_by,
        limits,
    )


def relaxing(
    action: str,
    organization: Rule,
    hours: int | None,
    row: dict[str, Any],
    roster: dict[str, str],
) -> list[str]:
    """The fields of an override's `row` for `action` that would relax the organization's row: off where it is on, fewer approvals, a longer expiry on any scope, a role it does not name, or a member who is neither named by it nor holds one of its roles in the project's team (`roster`)."""
    if not organization.enabled:
        return []

    if not row["enabled"]:
        return [f"{action}.enabled: the organization's policy holds it"]

    found = []

    if row["required"] < organization.required:
        found.append(f"{action}.required: at least {organization.required} approvals")

    if any(
        expires_hours(action, c, row["expires_hours"]) > expires_hours(action, c, hours)
        for c in criticalities_of(action)
    ):
        found.append(f"{action}.expires_hours: no longer than the organization's")

    roles = [r for r in row["roles"] if r not in organization.roles]

    if roles:
        found.append(
            f"{action}.roles: {', '.join(roles)} is not an approver role of the organization's policy"
        )

    members = [
        m
        for m in row["member_ids"]
        if m not in organization.member_ids and roster.get(m) not in organization.roles
    ]

    if members:
        found.append(
            f"{action}.member_ids: {', '.join(members)} is not an approver of the organization's policy"
        )

    return found


def default_rule() -> Rule:
    return Rule(False, 1, DEFAULT_ROLES, ())


class PolicyService:
    def __init__(self, db: DbSession) -> None:
        self.db = db
        self.store = PolicyStore(db)
        self.people = PeopleReads(db)

    def effective(self, organization_id: str, project_id: str | None) -> Effective:
        """The organization's policy, else the defaults (nothing held); for a project with its own, that one merged with the organization's, the stricter value of each field winning. An action missing from a saved set takes its default."""
        organization = self._of(
            self.store.policy_set(organization_id, None), "organization"
        )
        found = (
            self.store.policy_set(organization_id, project_id) if project_id else None
        )

        if found is None:
            return organization

        return merged(organization, self._of(found, "project"))

    def own(self, organization_id: str, project_id: str) -> Effective | None:
        """A project's override as saved, before the organization's policy hardens it."""
        found = self.store.policy_set(organization_id, project_id)

        return self._of(found, "project") if found is not None else None

    def _of(self, found: ApprovalPolicySet | None, source: str) -> Effective:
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
        """The policy shown for the organization (`project_id` None) or for one project: what applies there, with whether that project keeps its own, the organization's policy it can only harden, and the fields of its saved override that would relax it and so do not apply."""
        policy = self.effective(organization_id, project_id)
        editor = self.people.users({policy.updated_by} if policy.updated_by else set())
        found = {
            "project_id": project_id,
            "source": policy.source,
            "overridden": policy.source == "project",
            "rules": self._rules(policy),
            "actions": [
                {
                    "action": a.id,
                    "kind": a.kind,
                    "label": a.label,
                    "hint": a.hint,
                    "enforced": a.enforced,
                    **self._shown(policy, a.id),
                    "default_expires_hours": a.expires_hours,
                }
                for a in ACTIONS
            ],
            "updated_at": policy.updated_at,
            "updated_by": people.label(editor.get(policy.updated_by or "")),
            "organization": None,
            "ineffective": [],
        }

        if project_id is None:
            return found

        organization = self.effective(organization_id, None)
        own = self.own(organization_id, project_id)
        project = self.people.project(project_id)
        roster = (
            {user.id: role for user, role in self.people.roster(project.team_id)}
            if project is not None and project.team_id
            else {}
        )

        return {
            **found,
            "organization": {
                "rules": self._rules(organization),
                "actions": [
                    {"action": a, **self._shown(organization, a)} for a in ACTION_IDS
                ],
            },
            "ineffective": [
                *(
                    f"rules.{name}"
                    for name in ("no_self_approval", "email_approvers")
                    if own is not None
                    and getattr(organization, name)
                    and not getattr(own, name)
                ),
                *(
                    field.split(":")[0]
                    for a in ACTION_IDS
                    if own is not None
                    for field in relaxing(
                        a,
                        organization.rule(a),
                        organization.expires_hours(a),
                        self._shown(own, a),
                        roster,
                    )
                ),
            ],
        }

    @staticmethod
    def _rules(policy: Effective) -> dict[str, bool]:
        return {
            "email_approvers": policy.email_approvers,
            "no_self_approval": policy.no_self_approval,
        }

    @staticmethod
    def _shown(policy: Effective, action: str) -> dict[str, Any]:
        rule = policy.rule(action)

        return {
            "enabled": rule.enabled,
            "required": rule.required,
            "roles": list(rule.roles),
            "member_ids": list(rule.member_ids),
            "expires_hours": policy.expires_hours(action),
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
        own = self.own(organization_id, project_id) if project_id else None
        merged: dict[str, dict[str, Any]] = {
            a: {
                "enabled": current.rule(a).enabled,
                "required": current.rule(a).required,
                "roles": list(current.rule(a).roles),
                "member_ids": list(current.rule(a).member_ids),
                "expires_hours": own.rows[a][1] if own else current.expires_hours(a),
            }
            for a in ACTION_IDS
        }

        for row in actions:
            action = str(row.get("action") or "")

            if action not in BY_ID:
                raise Invalid(f"no approval action {action!r}")

            merged[action] = self._checked(organization_id, project, action, row)

        saved_rules = {
            "email_approvers": current.email_approvers,
            "no_self_approval": current.no_self_approval,
            **(rules or {}),
        }

        if project is not None:
            self._hardens(
                organization_id,
                project,
                saved_rules,
                {str(r.get("action")): merged[str(r.get("action"))] for r in actions},
            )

        return self.store.save(
            organization_id, project_id, saved_rules, merged, user_id
        )

    def _hardens(
        self,
        organization_id: str,
        project: Project,
        rules: dict[str, bool],
        actions: dict[str, dict[str, Any]],
    ) -> None:
        """A project's override only hardens the organization's policy: 422 naming each field that would relax it."""
        organization = self.effective(organization_id, None)
        relaxed = [
            f"rules.{name}: the organization's policy has it on"
            for name in ("no_self_approval", "email_approvers")
            if getattr(organization, name) and not rules.get(name)
        ]
        roster = (
            {user.id: role for user, role in self.people.roster(project.team_id)}
            if project.team_id
            else {}
        )

        for action, row in actions.items():
            relaxed += relaxing(
                action,
                organization.rule(action),
                organization.expires_hours(action),
                row,
                roster,
            )

        if relaxed:
            raise Unprocessable(
                "a project's policy can only harden the organization's: "
                + "; ".join(relaxed)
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
