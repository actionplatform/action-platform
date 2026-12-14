"""The agent sessions of an app: opened, changed and closed by the person driving the agent."""

from __future__ import annotations

from action_platform.remote.resources.base import Resource, _as
from action_platform.remote.schemas import AgentSession, AgentSessions


def _base(project: str, app: str) -> str:
    return f"projects/{project}/apps/{app}/agent-sessions"


class AgentSessionsAPI(Resource):
    def agent_sessions(
        self,
        project: str,
        app: str,
        status: str | None = None,
        actor: str | None = None,
        limit: int | None = None,
        organization: str | None = None,
    ) -> AgentSessions:
        query = {
            k: v
            for k, v in (("status", status), ("actor", actor), ("limit", limit))
            if v
        }

        return _as(
            AgentSessions,
            self._call("GET", _base(project, app), None, organization, **query),
        )

    def agent_session(
        self, project: str, app: str, session: str, organization: str | None = None
    ) -> AgentSession:
        return _as(
            AgentSession,
            self._call("GET", f"{_base(project, app)}/{session}", None, organization),
        )

    def create_agent_session(
        self, project: str, app: str, body: dict, organization: str | None = None
    ) -> AgentSession:
        return _as(
            AgentSession, self._call("POST", _base(project, app), body, organization)
        )

    def update_agent_session(
        self,
        project: str,
        app: str,
        session: str,
        body: dict,
        organization: str | None = None,
    ) -> AgentSession:
        return _as(
            AgentSession,
            self._call("PATCH", f"{_base(project, app)}/{session}", body, organization),
        )

    def close_agent_session(
        self,
        project: str,
        app: str,
        session: str,
        body: dict,
        organization: str | None = None,
    ) -> AgentSession:
        return _as(
            AgentSession,
            self._call(
                "POST", f"{_base(project, app)}/{session}/close", body, organization
            ),
        )
