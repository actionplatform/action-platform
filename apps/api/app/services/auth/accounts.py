"""Sign up and sign in: users and their passwords."""

from action_platform.runtime.settings import settings
from app.core.auth.passwords import verify_password
from app.core.auth.secrets import same_setup_token
from app.core.db.models import (
    Invitation,
    Session,
    User,
)
from app.services.auth.base import (
    INVITATION_GONE,
    PASSWORD_MIN,
    PROVIDER,
    now,
)
from app.services.auth.errors import (
    AuthError,
    Forbidden,
)
from app.services.auth.sessions import Sessions


class Accounts(Sessions):
    def user_count(self) -> int:
        return self.store.user_count()

    def organization_count(self) -> int:
        return self.store.organization_count()

    def setup_token(self) -> str:
        """`AP_SETUP_TOKEN` when set, otherwise the one derived from the auth secret."""
        return settings.api.setup_token.strip() or self.secrets.setup_token()

    def sign_up(
        self,
        name: str,
        email: str,
        password: str,
        invitation_id: str | None = None,
        setup_token: str | None = None,
    ) -> tuple[User, Session]:
        email = email.strip().lower()
        name = name.strip()

        if not name or not email:
            raise AuthError("invalid", "name and email are required")

        if len(password) < PASSWORD_MIN:
            raise AuthError(
                "weak_password", f"password needs at least {PASSWORD_MIN} characters"
            )

        invitation = self.db.get(Invitation, invitation_id) if invitation_id else None

        if self.user_count() == 0:
            if not same_setup_token(setup_token or "", self.setup_token()):
                raise AuthError(
                    "setup_token",
                    "the first account needs the setup token: run `action-platform-api setup token` in the API container",
                    403,
                )
        else:
            if (
                invitation is None
                or invitation.status != "pending"
                or invitation.expires_at < now()
            ):
                raise Forbidden("sign-up is closed: an owner has to invite you")

            if not self.store.invitation_holds(invitation):
                raise Forbidden(INVITATION_GONE)

            if invitation.email is not None and invitation.email.lower() != email:
                raise Forbidden("this invitation was sent to another address")

        if self.store.user_by_email(email):
            raise AuthError("exists", "an account with this email already exists", 409)

        user = self.new_user(name, email, password)

        return user, self.open_session(user)

    def sign_in(
        self,
        email: str,
        password: str,
        ip: str | None = None,
        user_agent: str | None = None,
    ) -> tuple[User, Session]:
        user = self.store.user_by_email(email.strip().lower())
        account = self.store.account(user.id, PROVIDER) if user else None

        if (
            user is None
            or account is None
            or not verify_password(account.password, password)
        ):
            raise AuthError("invalid_credentials", "email or password is wrong", 401)

        return user, self.open_session(user, ip, user_agent)
