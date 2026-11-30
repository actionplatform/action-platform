"""What every part of the auth service shares: the database session, the secrets, the constants, the identity shape."""

import re
import secrets
import string
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.core.auth.passwords import hash_password
from app.core.auth.secrets import Secrets
from app.core.db import DbSession
from app.core.db.models import Account, Organization, Session, User
from app.repositories.auth import AuthStore
from app.schemas.refs import SessionRef
from app.services.auth.errors import Unauthenticated

SESSION_TTL = timedelta(days=7)
SESSION_REFRESH_AFTER = timedelta(days=1)
DEVICE_TTL = timedelta(minutes=10)
DEVICE_INTERVAL = 3
TOKEN_TTL = timedelta(days=90)
ADMIN_TOKEN_TTL = timedelta(days=30)
ISSUER = "action-platform"
AUDIENCE = "action-platform/api/v1"
PASSWORD_MIN = 8
USER_CODE_ALPHABET = string.ascii_uppercase + string.digits
PROVIDER = "credential"
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
INVITATION_GONE = "this invitation is no longer valid: whoever sent it may no longer invite with this role; ask an owner or admin for a new one"


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def new_id() -> str:
    return str(uuid.uuid4())


def _token(length: int = 32) -> str:
    alphabet = string.ascii_letters + string.digits

    return "".join(secrets.choice(alphabet) for _ in range(length))


@dataclass(frozen=True)
class Identity:
    """Who a request is: the user, the session it rides on, the organization it acts in and the role there."""

    user: User
    session: Session
    organization: Organization | None
    role: str | None


class AuthBase:
    def __init__(
        self, db: DbSession, secrets: Secrets, verification_uri: str = "/device"
    ) -> None:
        self.db = db
        self.secrets = secrets
        self.verification_uri = verification_uri
        self.store = AuthStore(db)

    def session_row(self, session: SessionRef) -> Session:
        row = self.db.get(Session, session.id)

        if row is None:
            raise Unauthenticated()

        return row

    def team_roles(self, user_id: str, organization_id: str) -> list[str]:
        """The user's role in each team of the organization."""
        return self.store.team_roles(user_id, organization_id)

    def new_user(
        self,
        name: str,
        email: str,
        password: str,
        must_change_password: bool = False,
    ) -> User:
        """A user with a password account; `must_change_password` when someone else chose the password."""
        moment = now()
        user = User(
            id=new_id(),
            name=name,
            email=email,
            email_verified=False,
            must_change_password=must_change_password,
            created_at=moment,
            updated_at=moment,
        )
        self.db.add(user)
        self.db.add(
            Account(
                id=new_id(),
                account_id=user.id,
                provider_id=PROVIDER,
                user_id=user.id,
                password=hash_password(password),
                created_at=moment,
                updated_at=moment,
            )
        )
        self.db.flush()

        return user
