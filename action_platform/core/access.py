"""Roles, permissions and token scopes: the one place that says who may do what."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

ORG_ROLES = ("owner", "admin", "member")
ADMIN_ROLES = ("owner", "admin")
TEAM_ROLES = ("maintainer", "deployer", "developer", "viewer")
ROLES = ORG_ROLES
PERMISSIONS = (
    "org.manage",
    "team.manage",
    "project.manage",
    "app.release",
    "app.configure",
    "app.flow",
    "app.sync",
    "secrets.view",
    "secrets.write",
    "secrets.delete",
    "secrets.token",
    "secrets.audit",
    "hub.read",
    "hub.publish",
    "hub.admin",
)
ORG_PERMISSIONS = ("org.manage",)
PROJECT_PERMISSIONS = (
    "project.manage",
    "app.release",
    "app.configure",
    "app.flow",
    "app.sync",
    "secrets.view",
    "secrets.write",
    "secrets.delete",
    "secrets.token",
    "secrets.audit",
)
SECRETS = (
    "secrets.view",
    "secrets.write",
    "secrets.delete",
    "secrets.token",
    "secrets.audit",
)
LEGACY_PERMISSIONS: dict[str, tuple[str, ...]] = {"secrets.manage": SECRETS}
SCOPES = ("read", "write", "release", "admin")

GRANTS: dict[str, tuple[str, ...]] = {
    "owner": PERMISSIONS,
    "admin": PERMISSIONS,
    "member": ("hub.read",),
    "maintainer": (
        "team.manage",
        "project.manage",
        "app.release",
        "app.configure",
        "app.flow",
        "app.sync",
        *SECRETS,
        "hub.read",
        "hub.publish",
        "hub.admin",
    ),
    "deployer": (
        "app.release",
        "app.configure",
        "app.flow",
        "app.sync",
        "secrets.view",
        "secrets.write",
        "hub.read",
        "hub.publish",
    ),
    "developer": (
        "app.configure",
        "app.flow",
        "app.sync",
        "secrets.view",
        "secrets.write",
        "hub.read",
        "hub.publish",
    ),
    "viewer": ("hub.read",),
}

SCOPE_PERMISSIONS: dict[str, tuple[str, ...]] = {
    "read": ("hub.read", "secrets.view"),
    "write": ("app.configure", "app.flow", "app.sync", "hub.publish", "secrets.write"),
    "release": (
        "app.release",
        "secrets.write",
        "secrets.delete",
        "secrets.token",
        "secrets.audit",
    ),
    "admin": (
        "project.manage",
        "team.manage",
        "org.manage",
        "hub.admin",
        *SECRETS,
    ),
}

DEFAULT_SCOPES = ("read", "write", "release", "admin")

ROLE_LABELS = {
    "owner": "Owner",
    "admin": "Admin",
    "member": "Member",
    "maintainer": "Maintainer",
    "deployer": "Deployer",
    "developer": "Developer",
    "viewer": "Viewer",
}

ROLE_DESCRIPTIONS = {
    "owner": "Everything, including deleting the organization. At least one per organization.",
    "admin": "Members, teams, code hosts, settings, and every project and app action.",
    "member": "No organization management; what they do on a project comes from their role in the team that owns it.",
    "maintainer": "Everything a deployer can do, plus the team's projects and apps, the team's membership, deleting secrets, runtime tokens and the secrets access log.",
    "deployer": "Cuts releases, deploys, merges, edits configuration and writes secrets on any scope, plus everything a developer can do.",
    "developer": "Branches, pull requests, commits, configuration and sync; sees secrets and writes them on scopes of low criticality. No releases.",
    "viewer": "Read-only access to the team's projects, apps, releases and activity. No secrets.",
}

PERMISSION_DESCRIPTIONS = {
    "org.manage": "Manage members, teams, code hosts and settings",
    "team.manage": "Add and remove a team's members and change their team role",
    "project.manage": "Create and delete projects, add and remove apps",
    "app.release": "Create releases, deploy and merge pull requests",
    "app.configure": "Edit configuration, deploy target, services and commit",
    "app.flow": "Start branches, check out, push and open pull requests",
    "app.sync": "Sync workspaces with the code host",
    "secrets.view": "List the secrets of the project's apps and their runtime tokens; never a value",
    "secrets.write": "Create, update and retry secrets; a scope of criticality medium or above also needs app.release",
    "secrets.delete": "Delete secrets",
    "secrets.token": "Issue and revoke runtime tokens",
    "secrets.audit": "Read the secrets access log",
    "hub.read": "Find, download and install hub items",
    "hub.publish": "Create hub items and publish their versions",
    "hub.admin": "Yank hub versions",
}

SCOPE_INFO = {
    "read": ("Read", "List projects, apps, releases, branches and activity"),
    "write": ("Write", "Configuration, branches, pull requests, commits and sync"),
    "release": ("Release", "Create releases, and write, delete and audit secrets"),
    "admin": ("Admin", "Projects, apps, teams, members, code hosts and settings"),
}

TEAM_RANK = {role: len(TEAM_ROLES) - i for i, role in enumerate(TEAM_ROLES)}


def normalize_role(value: str | None) -> str | None:
    """The organization role a stored value stands for: owner and admin as they are, member for anything else known."""
    if not value:
        return None

    if value in ADMIN_ROLES:
        return value

    return "member" if value in ORG_ROLES or value in TEAM_ROLES else None


def normalize_team_role(value: str | None) -> str | None:
    return value if value in TEAM_ROLES else None


def highest_team_role(roles: Iterable[str | None]) -> str | None:
    known = [r for r in roles if r in TEAM_ROLES]

    return max(known, key=TEAM_RANK.__getitem__) if known else None


def can(role: str | None, permission: str) -> bool:
    if role not in GRANTS:
        return False

    if permission in LEGACY_PERMISSIONS:
        return all(p in GRANTS[role] for p in LEGACY_PERMISSIONS[permission])

    return permission in GRANTS[role]


def expand_permissions(permissions: Iterable[str]) -> list[str]:
    """`permissions` with every legacy name replaced by the permissions it stands for."""
    expanded: list[str] = []

    for permission in permissions:
        for p in LEGACY_PERMISSIONS.get(permission, (permission,)):
            if p not in expanded:
                expanded.append(p)

    return expanded


def grants_of(role: str | None) -> dict[str, bool]:
    return {p: can(role, p) for p in PERMISSIONS}


def parse_scopes(value: str | None) -> list[str]:
    parts = {p for p in (value or "").replace(",", " ").split() if p in SCOPES}

    return [s for s in SCOPES if s in parts]


def scope_allows(scopes: list[str], permission: str | None) -> bool:
    if "read" not in scopes:
        return False

    if permission is None:
        return True

    if permission in LEGACY_PERMISSIONS:
        return all(scope_allows(scopes, p) for p in LEGACY_PERMISSIONS[permission])

    return any(permission in SCOPE_PERMISSIONS[s] for s in scopes)


def grantable_scopes(*roles: str | None) -> list[str]:
    """The scopes a token may carry for someone holding `roles` (their organization role and every team role): read always, any other when one of the permissions it adds over the scopes before it is granted."""
    return [
        s
        for s in SCOPES
        if s == "read" or any(can(r, p) for r in roles for p in _added_by(s))
    ]


def _added_by(scope: str) -> tuple[str, ...]:
    before = SCOPES[: SCOPES.index(scope)]

    return tuple(
        p
        for p in SCOPE_PERMISSIONS[scope]
        if not any(p in SCOPE_PERMISSIONS[b] for b in before)
    )


@dataclass(frozen=True)
class Grant:
    """What a token may reach: scopes, one organization or all, optionally one project or one app."""

    scope: list[str] = field(default_factory=list)
    organization_id: str | None = None
    project_id: str | None = None
    app_id: str | None = None

    def format(self) -> str:
        parts = list(self.scope)

        if self.organization_id:
            parts.append(f"org:{self.organization_id}")

        if self.project_id:
            parts.append(f"project:{self.project_id}")

        if self.app_id:
            parts.append(f"app:{self.app_id}")

        return " ".join(parts)

    @classmethod
    def parse(cls, value: str | None) -> Grant:
        ids: dict[str, str | None] = {"org": None, "project": None, "app": None}

        for part in (value or "").replace(",", " ").split():
            key, _, id = part.partition(":")

            if id and key in ids:
                ids[key] = id

        return cls(parse_scopes(value), ids["org"], ids["project"], ids["app"])


def catalog() -> dict:
    """The whole rule table, for anything that wants to display it."""
    return {
        "roles": [_role(role) for role in ORG_ROLES],
        "team_roles": [_role(role) for role in TEAM_ROLES],
        "permissions": [
            {"id": p, "description": PERMISSION_DESCRIPTIONS[p]} for p in PERMISSIONS
        ],
        "scopes": [
            {
                "id": scope,
                "label": SCOPE_INFO[scope][0],
                "description": SCOPE_INFO[scope][1],
                "permissions": list(SCOPE_PERMISSIONS[scope]),
            }
            for scope in SCOPES
        ],
        "default_scopes": list(DEFAULT_SCOPES),
    }


def _role(role: str) -> dict:
    return {
        "id": role,
        "label": ROLE_LABELS[role],
        "description": ROLE_DESCRIPTIONS[role],
        "permissions": list(GRANTS[role]),
        "grantable_scopes": grantable_scopes(role),
    }
