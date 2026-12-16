"""Roles, permissions and token scopes: the one place that says who may do what."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

ORG_ROLES = ("owner", "admin", "member")
ADMIN_ROLES = ("owner", "admin")
TEAM_ROLES = ("maintainer", "deployer", "developer", "viewer")
ROLES = ORG_ROLES
RISKS = ("low", "medium", "high", "critical")


@dataclass(frozen=True)
class Domain:
    """A service or area of the platform whose permissions are grouped together."""

    id: str
    label: str


@dataclass(frozen=True)
class Permission:
    """One thing a role may do: `<domain>.<action>`, what it allows, what it does not, and how much harm misuse does."""

    id: str
    domain: str
    title: str
    description: str
    risk: str


DOMAINS: tuple[Domain, ...] = (
    Domain("organization", "Organization"),
    Domain("settings", "Settings"),
    Domain("connect", "Connect"),
    Domain("team", "Teams"),
    Domain("project", "Projects"),
    Domain("app", "Apps"),
    Domain("secrets", "Secrets"),
    Domain("hub", "Registry"),
)

REGISTRY: tuple[Permission, ...] = (
    Permission(
        "org.manage",
        "organization",
        "Manage people",
        "Invite, remove and change the organization role of members, create and delete teams, run organization imports, manage service access, approval policies, freeze windows and template sources, and read the audit trail. Does not reach Connect or the organization settings, and only an owner gives or takes the owner role.",
        "high",
    ),
    Permission(
        "settings.manage",
        "settings",
        "Manage organization settings",
        "Rename the organization, set the commit identity, timezone, git-flow defaults, change flow, AI provider and key, the secrets policy, see the platform status, and delete the organization. Does not manage members or connections.",
        "critical",
    ),
    Permission(
        "connect.manage",
        "connect",
        "Manage connections",
        "Add, rotate and remove code hosts, CI hosts, OAuth apps, the GitHub App, webhooks, plugin connections (clouds, pipelines) and secret backends, and test them. Does not change members or settings.",
        "critical",
    ),
    Permission(
        "team.manage",
        "team",
        "Manage team membership",
        "Add and remove a team's members and change their team role. Does not create or delete teams nor change organization roles.",
        "medium",
    ),
    Permission(
        "project.manage",
        "project",
        "Manage projects",
        "Create and delete projects, add and remove apps, edit scopes, health checks, adoption and project approval overrides and freezes. Does not release or deploy.",
        "high",
    ),
    Permission(
        "app.release",
        "app",
        "Release and deploy",
        "Create releases, deploy, roll back and merge pull requests, and change scopes of criticality medium or above. Does not create or delete apps.",
        "high",
    ),
    Permission(
        "app.configure",
        "app",
        "Configure apps",
        "Edit an app's configuration, deploy target and services and commit the change. Does not release or deploy.",
        "medium",
    ),
    Permission(
        "app.flow",
        "app",
        "Work on branches",
        "Start branches, check out, push and open pull requests, and publish Action Studio's tasks and routines to Live. Does not merge.",
        "low",
    ),
    Permission(
        "app.sync",
        "app",
        "Sync workspaces",
        "Sync the platform's clone of an app with the code host. Changes nothing on the code host.",
        "low",
    ),
    Permission(
        "secrets.view",
        "secrets",
        "View secrets",
        "List the secrets of the project's apps and their runtime tokens. Never shows a value.",
        "low",
    ),
    Permission(
        "secrets.write",
        "secrets",
        "Write secrets",
        "Create, update and retry secrets. A scope of criticality medium or above also needs app.release. Does not delete secrets.",
        "medium",
    ),
    Permission(
        "secrets.delete",
        "secrets",
        "Delete secrets",
        "Delete secrets from the backend. Cannot be undone.",
        "high",
    ),
    Permission(
        "secrets.token",
        "secrets",
        "Issue runtime tokens",
        "Issue and revoke the runtime tokens apps read secrets with. Does not change the secrets themselves.",
        "high",
    ),
    Permission(
        "secrets.audit",
        "secrets",
        "Read the secrets log",
        "Read who read or changed which secret and when. Never shows a value.",
        "low",
    ),
    Permission(
        "hub.read",
        "hub",
        "Use the registry",
        "Find, download and install registry items. Does not publish.",
        "low",
    ),
    Permission(
        "hub.publish",
        "hub",
        "Publish to the registry",
        "Create registry items and publish their versions. Does not yank versions.",
        "medium",
    ),
    Permission(
        "hub.admin",
        "hub",
        "Administer the registry",
        "Yank registry versions so nobody installs them again.",
        "high",
    ),
)

PERMISSION_INDEX: dict[str, Permission] = {p.id: p for p in REGISTRY}
PERMISSIONS = tuple(PERMISSION_INDEX)
OWNER_ONLY = ("connect.manage", "settings.manage")
ORG_PERMISSIONS = ("org.manage", *OWNER_ONLY)
PROJECT_PERMISSIONS = tuple(
    p.id for p in REGISTRY if p.domain in ("project", "app", "secrets")
)
SECRETS = tuple(p.id for p in REGISTRY if p.domain == "secrets")
LEGACY_PERMISSIONS: dict[str, tuple[str, ...]] = {"secrets.manage": SECRETS}
SCOPES = ("read", "write", "release", "admin")

GRANTS: dict[str, tuple[str, ...]] = {
    "owner": PERMISSIONS,
    "admin": tuple(p for p in PERMISSIONS if p not in OWNER_ONLY),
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
        "settings.manage",
        "connect.manage",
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
    "owner": "Everything, including Connect, the organization settings and deleting the organization. At least one per organization.",
    "admin": "Members, teams, invitations, policies and every project and app action. Not Connect, the organization settings nor the owner role.",
    "member": "No organization management; what they do on a project comes from their role in the team that owns it.",
    "maintainer": "Everything a deployer can do, plus the team's projects and apps, the team's membership, deleting secrets, runtime tokens and the secrets access log.",
    "deployer": "Cuts releases, deploys, merges, edits configuration and writes secrets on any scope, plus everything a developer can do.",
    "developer": "Branches, pull requests, commits, configuration and sync; sees secrets and writes them on scopes of low criticality. No releases.",
    "viewer": "Read-only access to the team's projects, apps, releases and activity. No secrets.",
}

PERMISSION_DESCRIPTIONS = {p.id: p.description for p in REGISTRY}

SCOPE_INFO = {
    "read": ("Read", "List projects, apps, releases, branches and activity"),
    "write": ("Write", "Configuration, branches, pull requests, commits and sync"),
    "release": ("Release", "Create releases, and write, delete and audit secrets"),
    "admin": (
        "Admin",
        "Projects, apps, teams, members and, for an owner, connections and settings",
    ),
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


def _check_registry() -> None:
    domains = {d.id for d in DOMAINS}

    for p in REGISTRY:
        if p.domain not in domains or p.risk not in RISKS:
            raise ValueError(f"permission {p.id} has an unknown domain or risk")

    for role, granted in GRANTS.items():
        unknown = set(granted) - set(PERMISSIONS)

        if unknown:
            raise ValueError(f"role {role} grants unknown {sorted(unknown)}")

    for scope, granted in SCOPE_PERMISSIONS.items():
        unknown = set(granted) - set(PERMISSIONS)

        if unknown:
            raise ValueError(f"scope {scope} carries unknown {sorted(unknown)}")


_check_registry()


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
        "domains": [{"id": d.id, "label": d.label} for d in DOMAINS],
        "permissions": [
            {
                "id": p.id,
                "domain": p.domain,
                "title": p.title,
                "description": p.description,
                "risk": p.risk,
            }
            for p in REGISTRY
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
