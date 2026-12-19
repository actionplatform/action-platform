from __future__ import annotations

from datetime import datetime

from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import App
from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.modules.agents.models import AgentSession
from app.repositories.pagination import paginate
from app.schemas.common import Page

SEARCHED = (
    AgentSession.title,
    AgentSession.branch,
    AgentSession.repository,
    AgentSession.provider,
    AgentSession.model,
    AgentSession.actor_name,
)


def _detached():
    """Sessions of no app, or of an app removed since."""
    return or_(
        AgentSession.app_id.is_(None),
        ~exists().where(App.id == AgentSession.app_id),
    )


class SessionStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def find(
        self,
        app_id: str,
        statuses: tuple[str, ...] = (),
        actor_id: str | None = None,
        limit: int = 50,
    ) -> list[AgentSession]:
        """The app's sessions, newest first."""
        query = select(AgentSession).where(AgentSession.app_id == app_id)

        if statuses:
            query = query.where(AgentSession.status.in_(statuses))

        if actor_id:
            query = query.where(AgentSession.actor_id == actor_id)

        return list(
            self.db.scalars(
                query.order_by(AgentSession.created_at.desc(), AgentSession.id).limit(
                    limit
                )
            )
        )

    def of_organization(
        self,
        organization_id: str,
        statuses: tuple[str, ...] = (),
        actor_id: str | None = None,
        search: str | None = None,
        page: int = 1,
        per: int = 20,
    ) -> Page[AgentSession]:
        """The organization's sessions that belong to no app, or to an app removed since, newest first."""
        query = select(AgentSession).where(
            AgentSession.organization_id == organization_id, _detached()
        )

        if statuses:
            query = query.where(AgentSession.status.in_(statuses))

        if actor_id:
            query = query.where(AgentSession.actor_id == actor_id)

        if search:
            pattern = f"%{search.lower()}%"
            query = query.where(or_(*(column.ilike(pattern) for column in SEARCHED)))

        return paginate(
            self.db,
            query.order_by(AgentSession.created_at.desc(), AgentSession.id),
            page,
            per,
        )

    def get_of_organization(
        self, organization_id: str, session_id: str
    ) -> AgentSession | None:
        return self.db.scalars(
            select(AgentSession).where(
                AgentSession.organization_id == organization_id,
                _detached(),
                AgentSession.id == session_id,
            )
        ).one_or_none()

    def stale(
        self,
        statuses: tuple[str, ...],
        before: datetime,
        organization_id: str | None = None,
        app_id: str | None = None,
    ) -> list[AgentSession]:
        """Sessions in `statuses` unchanged since `before`, in one organization or app when given."""
        query = select(AgentSession).where(
            AgentSession.status.in_(statuses), AgentSession.updated_at < before
        )

        if organization_id:
            query = query.where(AgentSession.organization_id == organization_id)

        if app_id:
            query = query.where(AgentSession.app_id == app_id)

        return list(self.db.scalars(query))

    def get(self, app_id: str, session_id: str) -> AgentSession | None:
        return self.db.scalars(
            select(AgentSession).where(
                AgentSession.app_id == app_id, AgentSession.id == session_id
            )
        ).one_or_none()

    def count_open(self, app_id: str, statuses: tuple[str, ...]) -> int:
        return int(
            self.db.scalar(
                select(func.count())
                .select_from(AgentSession)
                .where(AgentSession.app_id == app_id, AgentSession.status.in_(statuses))
            )
            or 0
        )

    def create(self, values: dict) -> AgentSession:
        moment = now()
        started = values.pop("created_at", None) or moment
        row = AgentSession(id=new_id(), created_at=started, updated_at=moment, **values)
        self.db.add(row)
        self.db.flush()

        return row

    def update(self, row: AgentSession, values: dict) -> AgentSession:
        for key, value in values.items():
            setattr(row, key, value)

        row.updated_at = now()
        self.db.flush()

        return row
