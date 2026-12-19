"""The agent sessions of an app: opened, changed and closed by the person driving the agent."""

from __future__ import annotations

from action_platform.remote.resources.base import Resource, _as
from action_platform.remote.schemas import (
    AgentSession,
    AgentSessionEvent,
    AgentSessionEvents,
    AgentSessions,
    AgentSettings,
)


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
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/agent-sessions",
                None,
                organization,
                **query,
            ),
        )

    def agent_session(
        self, project: str, app: str, session: str, organization: str | None = None
    ) -> AgentSession:
        return _as(
            AgentSession,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/agent-sessions/{session}",
                None,
                organization,
            ),
        )

    def create_agent_session(
        self, project: str, app: str, body: dict, organization: str | None = None
    ) -> AgentSession:
        return _as(
            AgentSession,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/agent-sessions",
                body,
                organization,
            ),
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
            self._call(
                "PATCH",
                f"projects/{project}/apps/{app}/agent-sessions/{session}",
                body,
                organization,
            ),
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
                "POST",
                f"projects/{project}/apps/{app}/agent-sessions/{session}/close",
                body,
                organization,
            ),
        )

    def create_organization_agent_session(
        self, body: dict, organization: str | None = None
    ) -> AgentSession:
        """Open a session of the organization alone, outside any app."""
        return _as(
            AgentSession, self._call("POST", "agent-sessions", body, organization)
        )

    def close_organization_agent_session(
        self, session: str, body: dict, organization: str | None = None
    ) -> AgentSession:
        return _as(
            AgentSession,
            self._call("POST", f"agent-sessions/{session}/close", body, organization),
        )

    def agent_session_events(
        self, project: str, app: str, session: str, organization: str | None = None
    ) -> AgentSessionEvents:
        return _as(
            AgentSessionEvents,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/agent-sessions/{session}/events",
                None,
                organization,
            ),
        )

    def record_agent_session_event(
        self,
        project: str,
        app: str,
        session: str,
        body: dict,
        organization: str | None = None,
    ) -> AgentSessionEvent:
        return _as(
            AgentSessionEvent,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/agent-sessions/{session}/events",
                body,
                organization,
            ),
        )

    def agent_settings(
        self, project: str, organization: str | None = None
    ) -> AgentSettings:
        return _as(
            AgentSettings,
            self._call(
                "GET", f"projects/{project}/agent-sessions/settings", None, organization
            ),
        )

    def set_agent_settings(
        self, project: str, body: dict, organization: str | None = None
    ) -> AgentSettings:
        return _as(
            AgentSettings,
            self._call(
                "PUT",
                f"projects/{project}/agent-sessions/settings",
                body,
                organization,
            ),
        )
