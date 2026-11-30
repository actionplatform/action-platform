from collections.abc import Iterable
from dataclasses import dataclass, field

from action_platform.core.access import (
    ADMIN_ROLES,
    PERMISSIONS,
    PROJECT_PERMISSIONS,
    can,
    parse_scopes,
    scope_allows,
)
from app.core.auth.cookies import SessionCookie
from app.core.auth.jwt import looks_like_jwt
from app.core.db import DbSession
from app.core.db.models import Organization, Project, User
from app.core.errors import Forbidden
from app.repositories.organization import OrganizationRepository
from app.repositories.projects import ProjectReach
from app.schemas.refs import ProjectRef
from app.services.auth.service import AuthService


@dataclass
class Caller:
    """Who is calling `/api/v1`: the person, the organizations they belong to (with role), the teams they are in (with role), and what the token — if any — limits them to."""

    user: User
    organizations: list[tuple[Organization, str | None]]
    organization: Organization | None
    all_organizations: bool
    scope: list[str] | None
    token_id: str | None
    project_id: str | None
    app_id: str | None
    session_token: str | None
    client: str | None = None
    aliases: dict[str, str] = field(default_factory=dict)
    extra: dict = field(default_factory=dict)
    memberships: list[tuple[str, str, str]] = field(default_factory=list)

    @property
    def teams(self) -> dict[str, str]:
        """team id → the caller's role in it."""
        return {team_id: role for _, team_id, role in self.memberships}

    def team_roles_in(self, organization_id: str | None) -> dict[str, str]:
        return {t: r for o, t, r in self.memberships if o == organization_id}

    def role_in(self, organization_id: str | None) -> str | None:
        return next(
            (role for org, role in self.organizations if org.id == organization_id),
            None,
        )

    def member_of(self, id_or_slug: str) -> Organization | None:
        current = next(
            (
                org
                for org, _ in self.organizations
                if org.id == id_or_slug or org.slug == id_or_slug
            ),
            None,
        )

        if current is not None:
            return current

        renamed = self.aliases.get(id_or_slug)

        return (
            next((org for org, _ in self.organizations if org.id == renamed), None)
            if renamed
            else None
        )

    def allows(
        self, organization_id: str | None, permission: str | None
    ) -> tuple[bool, str]:
        role = self.role_in(organization_id) if organization_id else None

        if organization_id and permission and not can(role, permission):
            return False, f"your role ({role or 'none'}) lacks {permission}"

        if self.scope is not None and not scope_allows(self.scope, permission):
            return (
                False,
                f"the token's scope ({' '.join(self.scope)}) does not allow {permission or 'read'}",
            )

        return True, ""

    def permissions_in(self, organization_id: str | None) -> dict[str, bool]:
        role = self.role_in(organization_id) if organization_id else None

        return {
            p: (can(role, p) if organization_id else True)
            and (self.scope is None or scope_allows(self.scope, p))
            for p in PERMISSIONS
        }

    def require_org(self, organization_id: str, permission: str) -> None:
        """An organization-wide permission: the organization role ∩ the token's scope, and a token not limited to one project or app."""
        ok, why = self.allows(organization_id, permission)

        if not ok:
            raise Forbidden(why)

        if self.project_id or self.app_id:
            raise Forbidden(
                "a token limited to a project or app cannot manage the organization"
            )

    def may_leave(self) -> tuple[bool, str]:
        """Leaving an organization is the caller's own change: a session, or a token that may write and is not limited to a project or app."""
        if self.project_id or self.app_id:
            return (
                False,
                "a token limited to a project or app cannot leave the organization",
            )

        if self.scope is not None and not set(self.scope) - {"read"}:
            return False, "a read-only token cannot leave the organization"

        return True, ""

    def is_admin(self, organization_id: str | None) -> bool:
        return self.role_in(organization_id) in ADMIN_ROLES

    def owns_instance(self) -> bool:
        """Whether the caller sees the instance, as Admin → Instance does: `owner` of the organization it acts in (of any of its organizations with every one in reach), with a token that may manage it and is not limited to a project or app."""
        if self.project_id or self.app_id:
            return False

        if self.all_organizations:
            acting = [org.id for org, _ in self.organizations]
        elif self.organization is not None:
            acting = [self.organization.id]
        else:
            return False

        return any(
            self.role_in(org) == "owner" and self.allows(org, "org.manage")[0]
            for org in acting
        )

    def acts_in(self, organization_id: str | None) -> bool:
        """A session acts in any of the person's organizations; a token only in the one it was issued for, unless it reaches every one."""
        if self.scope is None or self.all_organizations or self.organization is None:
            return True

        return organization_id == self.organization.id

    def project_role(self, project: ProjectRef) -> str | None:
        """The role that decides what the caller does on `project`: owner or admin from the organization, else their role in the team that owns it; None when that is no role at all."""
        role = self.role_in(project.organization_id)

        if role is None:
            return None

        if role in ADMIN_ROLES:
            return role

        return self.teams.get(project.team_id) if project.team_id else None

    def project_reach(self, organization_ids: Iterable[str]) -> ProjectReach:
        """The projects of `organization_ids` the caller reaches, as a query reads them: what `reaches` says one project at a time."""
        wanted = {
            o
            for o in organization_ids
            if self.role_in(o) is not None and self.acts_in(o)
        }

        return ProjectReach(
            organizations=frozenset(wanted),
            administered=frozenset(o for o in wanted if self.role_in(o) in ADMIN_ROLES),
            teams=frozenset(
                t for o, t, role in self.memberships if o in wanted and role
            ),
            project_id=self.project_id,
        )

    def reaches(self, project: Project, app_id: str | None = None) -> bool:
        """Whether the project (and the app, when given) exists for the caller: a role on it, and inside the token's project or app."""
        if self.project_role(project) is None:
            return False

        if not self.acts_in(project.organization_id):
            return False

        if self.project_id and project.id != self.project_id:
            return False

        if self.app_id and app_id is not None:
            return app_id == self.app_id

        return True

    def project_permissions(self, project: Project) -> dict[str, bool] | None:
        """What the caller may do on `project` — the role there narrowed by the token's scope — or None when the project does not exist for them."""
        if not self.reaches(project):
            return None

        role = self.project_role(project)

        return {
            p: can(role, p) and (self.scope is None or scope_allows(self.scope, p))
            for p in PROJECT_PERMISSIONS
        }

    def may(self, project: ProjectRef, permission: str | None) -> tuple[bool, str]:
        role = self.project_role(project)

        if permission and not can(role, permission):
            return (
                False,
                f"your role on this project ({role or 'none'}) lacks {permission}",
            )

        if self.scope is not None and not scope_allows(self.scope, permission):
            return (
                False,
                f"the token's scope ({' '.join(self.scope)}) does not allow {permission or 'read'}",
            )

        return True, ""


def resolve_caller(
    headers: dict[str, str], db: DbSession, auth: AuthService
) -> Caller | None:
    directory = OrganizationRepository(db)
    authorization = headers.get("authorization", "")
    bearer = (
        authorization[7:].strip() if authorization.lower().startswith("bearer ") else ""
    )
    client = (headers.get("x-action-platform-client") or "").strip()[:120] or None

    if bearer and looks_like_jwt(bearer):
        token = auth.verify_token(bearer, client)

        if token is None:
            return None

        organizations = directory.organizations_of(token.user_id)
        organization = (
            next((o for o, _ in organizations if o.id == token.organization_id), None)
            if token.organization_id
            else None
        )

        if token.organization_id and organization is None:
            return None

        return Caller(
            user=token.user,
            organizations=organizations,
            organization=organization,
            all_organizations=token.organization_id is None,
            scope=parse_scopes(token.scope),
            token_id=token.id,
            project_id=token.project_id,
            app_id=token.app_id,
            session_token=None,
            client=client,
            aliases=directory.slug_aliases([o.id for o, _ in organizations]),
            memberships=directory.memberships_of(token.user_id),
        )

    session = None

    if bearer:
        session = auth.session_from_token(bearer)

    if session is None and headers.get("x-session-token"):
        session = auth.session_from_token(headers["x-session-token"])

    if session is None and headers.get("x-session-cookie"):
        session = auth.session_from_cookie(headers["x-session-cookie"])

    if session is None and headers.get("cookie"):
        session = auth.session_from_cookie(SessionCookie.value(headers["cookie"]))

    if session is None:
        return None

    organizations = directory.organizations_of(session.user_id)
    identity = auth.identity_among(session, organizations)

    return Caller(
        user=identity.user,
        organizations=organizations,
        organization=identity.organization,
        all_organizations=False,
        scope=None,
        token_id=None,
        project_id=None,
        app_id=None,
        session_token=session.token,
        client=client,
        aliases=directory.slug_aliases([o.id for o, _ in organizations]),
        memberships=directory.memberships_of(identity.user.id),
    )
