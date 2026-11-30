"""Who a policy row resolves to on one project, what is wrong with it, and whether one person may decide a request."""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from app.modules.governance.services.approvals.catalog import APPROVER_ROLES

ESCALATION = "escalation:org_owners_admins"


@dataclass(frozen=True)
class Person:
    user_id: str
    name: str
    email: str | None
    role: str


@dataclass(frozen=True)
class Rule:
    """One action of a policy; `within` is the organization's row a project's override hardens, whose approvers bound its own."""

    enabled: bool
    required: int
    roles: tuple[str, ...]
    member_ids: tuple[str, ...]
    within: Rule | None = None


@dataclass(frozen=True)
class Approver:
    user_id: str
    name: str
    email: str | None
    rules: tuple[str, ...]

    def as_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "name": self.name,
            "email": self.email,
            "rules": list(self.rules),
        }


@dataclass(frozen=True)
class Warning:
    code: str
    message: str
    role: str | None = None


@dataclass(frozen=True)
class Resolution:
    approvers: list[Approver]
    escalated: bool
    warnings: list[Warning] = field(default_factory=list)

    @property
    def ids(self) -> list[str]:
        return [a.user_id for a in self.approvers]

    def text(self, required: int) -> str:
        names = ", ".join(a.name for a in self.approvers)
        count = len(self.approvers)
        people = "person" if count == 1 else "people"

        if self.escalated:
            return f"No team owns this project: escalates to the organization's owners and admins ({count} {people}): {names}."

        if not count:
            return "Resolves to nobody: requests for this action stay blocked until they expire."

        if count < required:
            return f"Needs {required} approvals but only {count} {people} can approve: {names}."

        return f"Resolves to {count} {people}: {names}."


def resolve(
    rule: Rule,
    team: str | None,
    roster: list[Person],
    admins: list[Person],
) -> Resolution:
    """The approvers of `rule` on a project owned by `team` (its `roster`, each with their team role); a project with no team escalates to the organization's `admins`. A role with nobody in it escalates nowhere. With `within`, only the approvers the organization's row also resolves to remain."""
    if team is None:
        return _escalated(rule, admins)

    if rule.within is not None:
        return _bounded(rule, rule.within, team, roster, admins)

    warnings: list[Warning] = []
    rules: dict[str, list[str]] = {}
    people: dict[str, Person] = {}
    roles = [r for r in rule.roles if r in APPROVER_ROLES]

    if not roles and not rule.member_ids:
        warnings.append(
            Warning(
                "no_approver",
                "No approver selected: requests for this action could never be approved.",
            )
        )

    for role in roles:
        holders = [p for p in roster if p.role == role]

        if not holders:
            warnings.append(
                Warning(
                    "empty_role",
                    f"Nobody in the team holds the {role} role: it adds no approver.",
                    role,
                )
            )

        for p in holders:
            people[p.user_id] = p
            rules.setdefault(p.user_id, []).append(f"team_role:{role}")

    seated = {p.user_id: p for p in roster if p.role in APPROVER_ROLES}

    for user_id in rule.member_ids:
        seat = seated.get(user_id)

        if seat is None:
            warnings.append(
                Warning(
                    "not_in_team",
                    "A member chosen as approver is not in the project's team, or only as viewer: they add no approver.",
                )
            )

            continue

        people[user_id] = seat
        rules.setdefault(user_id, []).append(f"member:{user_id}")

    found = [
        Approver(p.user_id, p.name, p.email, tuple(rules[p.user_id]))
        for p in sorted(people.values(), key=lambda p: (p.name.lower(), p.user_id))
    ]

    return Resolution(found, False, warnings + _short(rule, len(found)))


def _bounded(
    rule: Rule, within: Rule, team: str, roster: list[Person], admins: list[Person]
) -> Resolution:
    own = resolve(replace(rule, within=None), team, roster, admins)
    allowed = set(resolve(within, team, roster, admins).ids)
    kept = [a for a in own.approvers if a.user_id in allowed]
    warnings = [w for w in own.warnings if w.code != "required_exceeds"]

    if len(kept) < len(own.approvers):
        warnings.append(
            Warning(
                "outside_organization",
                "An approver the project names is not one the organization's policy resolves to: they add no approver.",
            )
        )

    return Resolution(kept, False, warnings + _short(rule, len(kept)))


def _escalated(rule: Rule, admins: list[Person]) -> Resolution:
    found = [Approver(p.user_id, p.name, p.email, (ESCALATION,)) for p in admins]
    warnings = [
        Warning(
            "escalated",
            "No team owns this project: its requests go to the organization's owners and admins.",
        )
    ]

    if not found:
        warnings.append(
            Warning(
                "no_people", "The organization has no owner or admin to escalate to."
            )
        )

    return Resolution(found, True, warnings + _short(rule, len(found)))


def _short(rule: Rule, count: int) -> list[Warning]:
    if count and rule.required > count:
        return [
            Warning(
                "required_exceeds",
                f"Needs {rule.required} approvals but only {count} can approve.",
            )
        ]

    return []


def may_decide(
    user_id: str,
    requester_id: str | None,
    approvers: list[str],
    no_self_approval: bool,
) -> tuple[bool, str]:
    """Whether `user_id` decides a request resolved to `approvers`: one of them, and not its requester unless they are the only one (or the rule is off)."""
    if user_id not in approvers:
        return False, "you are not an approver of this request"

    if (
        no_self_approval
        and requester_id == user_id
        and any(a != user_id for a in approvers)
    ):
        return (
            False,
            "the requester cannot approve their own request while another approver exists",
        )

    return True, ""


def eligible(
    requester_id: str | None, approvers: list[str], no_self_approval: bool
) -> list[str]:
    """The approvers who may decide: all of them but the requester, unless the requester is the only one."""
    return [
        a
        for a in approvers
        if may_decide(a, requester_id, approvers, no_self_approval)[0]
    ]
