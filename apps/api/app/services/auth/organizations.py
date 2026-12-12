"""The organizations a user belongs to and the one the session is on."""

from action_platform.core.access import (
    ROLES,
    TEAM_ROLES,
    can,
)
from app.core.db.models import (
    Invitation,
    Member,
    Organization,
    OrganizationSetting,
    OrganizationSlugAlias,
    Session,
    User,
)
from app.core.shared.ids import HYPHEN_RULE, hyphens_ok
from app.repositories.base import DirectoryError
from app.repositories.organization import OrganizationRepository
from app.schemas.refs import SessionRef
from app.services.auth.base import (
    EMAIL,
    PASSWORD_MIN,
    AuthBase,
    Identity,
    new_id,
    now,
)
from app.services.auth.errors import (
    AuthError,
    Forbidden,
    Unauthenticated,
)


class Organizations(AuthBase):
    def organizations_of(self, user_id: str) -> list[Organization]:
        return [
            organization
            for organization, _ in OrganizationRepository(self.db).organizations_of(
                user_id
            )
        ]

    def role_in(self, user_id: str, organization_id: str | None) -> str | None:
        if not organization_id:
            return None

        return OrganizationRepository(self.db).role_in(user_id, organization_id)

    def identity_of(self, session: SessionRef) -> Identity:
        return self.identity_among(
            self.session_row(session),
            OrganizationRepository(self.db).organizations_of(session.user_id),
        )

    def identity_among(
        self, session: Session, organizations: list[tuple[Organization, str | None]]
    ) -> Identity:
        """The identity of `session` given the organizations its user belongs to, with the role in each; the first one becomes active when the session has none of them."""
        user = session.user

        if user is None:
            raise Unauthenticated()

        active = next(
            (
                pair
                for pair in organizations
                if pair[0].id == session.active_organization_id
            ),
            None,
        )

        if active is None and organizations:
            active = organizations[0]
            session.active_organization_id = active[0].id
            self.db.flush()

        organization, role = active if active else (None, None)

        return Identity(user, session, organization, role)

    def set_active_organization(
        self, session: SessionRef, organization_id: str
    ) -> Organization:
        organization = self.db.get(Organization, organization_id)

        if (
            organization is None
            or self.role_in(session.user_id, organization_id) is None
        ):
            raise Forbidden("you are not a member of this organization")

        self.session_row(session).active_organization_id = organization_id
        self.db.flush()

        return organization

    def create_organization(
        self,
        session: SessionRef,
        name: str,
        slug: str,
        git_author_name: str | None = None,
        git_author_email: str | None = None,
    ) -> Organization:
        name = name.strip()
        slug = slug.strip().lower()

        if not name or not slug:
            raise AuthError("invalid", "name and slug are required")

        if not hyphens_ok(slug):
            raise AuthError("invalid", f"slug {HYPHEN_RULE}")

        if self.store.organization_by_slug(slug) or self.db.get(
            OrganizationSlugAlias, slug
        ):
            raise AuthError(
                "exists", "an organization with this slug already exists", 409
            )

        moment = now()
        organization = Organization(
            id=new_id(), name=name, slug=slug, created_at=moment
        )
        self.db.add(organization)
        self.db.add(
            Member(
                id=new_id(),
                organization_id=organization.id,
                user_id=session.user_id,
                role="owner",
                created_at=moment,
            )
        )

        if git_author_name and git_author_email:
            self.db.add(
                OrganizationSetting(
                    organization_id=organization.id,
                    git_author_name=git_author_name,
                    git_author_email=git_author_email,
                    updated_at=moment,
                )
            )

        self.session_row(session).active_organization_id = organization.id
        self.db.flush()

        return organization

    def add_member_account(
        self,
        session: SessionRef,
        organization_id: str,
        name: str,
        email: str,
        password: str,
        role: str,
    ) -> tuple[User, Invitation | None]:
        """A new account is created and seated at once; an account that already exists is invited instead, and joins only by accepting."""
        mine = self.role_in(session.user_id, organization_id)

        if not can(mine, "org.manage"):
            raise Forbidden("only owners and admins can add members")

        if role == "owner" and mine != "owner":
            raise Forbidden("only an owner may give or take the owner role")

        if role not in ROLES and role not in TEAM_ROLES:
            raise AuthError(
                "invalid", f"role must be one of {', '.join(ROLES + TEAM_ROLES)}"
            )

        email = email.strip().lower()
        name = name.strip()

        if not EMAIL.match(email):
            raise AuthError("invalid", "enter a valid email")

        user = self.store.user_by_email(email)
        directory = OrganizationRepository(self.db)

        if user is not None:
            if self.role_in(user.id, organization_id) is not None:
                raise AuthError("exists", "already a member", 409)

            teams = (
                {directory.general_team(organization_id).id: "developer"}
                if role == "member"
                else None
            )

            try:
                invitation = directory.create_invitation(
                    organization_id, session.user_id, email, role, teams
                )
            except DirectoryError as e:
                raise AuthError("invalid", str(e)) from e

            return user, invitation

        if not name:
            raise AuthError("invalid", "name is required")

        if len(password) < PASSWORD_MIN:
            raise AuthError(
                "weak_password",
                f"password needs at least {PASSWORD_MIN} characters",
            )

        user = self.new_user(name, email, password, must_change_password=True)

        try:
            directory.seat_member(organization_id, user.id, role)
        except DirectoryError as e:
            raise AuthError("invalid", str(e)) from e

        return user, None
