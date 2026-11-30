"""Browser sessions: opened on sign in, read from a cookie or a bearer, listed and revoked."""

from app.core.db.models import (
    Session,
    User,
)
from app.core.errors import PasswordChangeRequired
from app.schemas.refs import SessionRef
from app.services.auth.base import (
    SESSION_REFRESH_AFTER,
    SESSION_TTL,
    AuthBase,
    _token,
    new_id,
    now,
)
from app.services.auth.errors import (
    AuthError,
    Unauthenticated,
)


class Sessions(AuthBase):
    def open_session(
        self, user: User, ip: str | None = None, user_agent: str | None = None
    ) -> Session:
        if user.disabled_at is not None:
            raise AuthError("disabled", "this account is disabled", 403)

        moment = now()
        active = self.store.first_organization_of(user.id)
        session = Session(
            id=new_id(),
            token=_token(32),
            user_id=user.id,
            expires_at=moment + SESSION_TTL,
            created_at=moment,
            updated_at=moment,
            ip_address=ip,
            user_agent=user_agent,
            active_organization_id=active,
        )
        self.db.add(session)
        self.db.flush()

        return session

    def cookie_for(self, session: SessionRef) -> str:
        return self.secrets.sign_cookie(session.token)

    def session_from_cookie(self, raw: str | None) -> Session | None:
        token = self.secrets.unsign_cookie(raw) if raw else None

        return self.session_from_token(token) if token else None

    def session_from_token(self, token: str | None) -> Session | None:
        if not token:
            return None

        session = self.store.session_by_token(token)

        if session is None:
            return None

        moment = now()
        user = session.user

        if session.expires_at < moment or user is None or user.disabled_at is not None:
            self.db.delete(session)
            self.db.flush()

            return None

        if moment - session.updated_at > SESSION_REFRESH_AFTER:
            session.updated_at = moment
            session.expires_at = moment + SESSION_TTL
            self.db.flush()

        return session

    def settled(self, session: SessionRef) -> SessionRef:
        """`session` when its user may use the platform; refused while the user still has to replace a password someone else chose."""
        user = self.db.get(User, session.user_id)

        if user is not None and user.must_change_password:
            raise PasswordChangeRequired()

        return session

    def require_session(self, token: str | None) -> Session:
        session = self.session_from_token(token)

        if session is None:
            raise Unauthenticated()

        return session

    def sign_out(self, token: str) -> None:
        session = self.store.session_by_token(token)

        if session:
            self.db.delete(session)
            self.db.flush()

    def sessions_of(self, user_id: str) -> list[Session]:
        rows = self.store.live_sessions(user_id, now())

        return sorted(rows, key=lambda s: s.updated_at, reverse=True)

    def revoke_session(self, user_id: str, id: str) -> bool:
        session = self.db.get(Session, id)

        if session is None or session.user_id != user_id:
            return False

        self.db.delete(session)
        self.db.flush()

        return True

    def end_sessions(self, user_id: str, keep: str | None = None) -> int:
        """Delete every session of the user but `keep`; the count of the ones that were live."""
        live = sum(1 for s in self.sessions_of(user_id) if s.id != keep)
        self.store.delete_sessions(user_id, keep)
        self.db.flush()

        return live
