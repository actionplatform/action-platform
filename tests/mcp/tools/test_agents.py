"""action_platform.mcp.tools.remote.agents — the agent session tools reach the app's sessions with the expected calls."""

from __future__ import annotations

import unittest
import unittest.mock
from typing import Any

from action_platform.mcp.annotations import ToolError
from action_platform.mcp.tools.remote import agents
from action_platform.remote.schemas import AppRef, ProjectRow

SESSION = {
    "id": "s1",
    "project_id": "p1",
    "app_id": "a1",
    "provider": "claude-code",
    "title": "Login",
    "status": "running",
    "created_at": "2026-12-01T10:00:00Z",
    "updated_at": "2026-12-01T10:00:00Z",
}


class Tools:
    def __init__(self) -> None:
        self.found: dict[str, Any] = {}

    def tool(self, name: str | None = None, **_: Any):
        def keep(fn):
            self.found[name or fn.__name__] = fn

            return fn

        return keep


class FakeRemote:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def agent_sessions(self, project, app, status, actor, limit, organization):
        self.calls.append(("list", project, app, status, actor, limit))

        return {"items": [SESSION], "can_write": True}

    def agent_session(self, project, app, session, organization):
        self.calls.append(("get", project, app, session))

        return SESSION

    def create_agent_session(self, project, app, body, organization):
        self.calls.append(("create", project, app, body))

        return SESSION

    def update_agent_session(self, project, app, session, body, organization):
        self.calls.append(("update", project, app, session, body))

        return SESSION

    def close_agent_session(self, project, app, session, body, organization):
        self.calls.append(("close", project, app, session, body))

        return {**SESSION, "status": body["status"]}

    def agent_session_events(self, project, app, session, organization):
        self.calls.append(("events", project, app, session))

        return {"items": []}

    def agent_settings(self, project, organization):
        self.calls.append(("visibility", project))

        return {"visibility": "project"}

    def set_agent_settings(self, project, body, organization):
        self.calls.append(("limit", project, body))

        return body

    def record_agent_session_event(self, project, app, session, body, organization):
        self.calls.append(("record", project, app, session, body))

        return {
            "id": "e1",
            "session_id": session,
            "created_at": "2026-12-01T10:00:00Z",
            **body,
        }


class AgentSessionsToolsTest(unittest.TestCase):
    def setUp(self):
        self.remote = FakeRemote()
        self.tools = Tools()
        found = unittest.mock.patch.object(
            agents,
            "app_in_project",
            lambda remote, app: (
                ProjectRow.model_validate(
                    {"id": "p1", "name": "Web", "slug": "web", "apps": []}
                ),
                AppRef.model_validate({"id": "a1", "registry_id": app, "name": "demo"}),
            ),
        )
        found.start()
        self.addCleanup(found.stop)
        agents.register(self.tools, self.remote)

    def call(self, name: str, **args: Any) -> Any:
        return self.tools.found[name](**args)

    def test_every_operation_is_a_tool(self):
        self.assertEqual(
            set(self.tools.found),
            {
                "agent_sessions_list",
                "agent_sessions_get",
                "agent_sessions_create",
                "agent_sessions_update",
                "agent_sessions_close",
                "agent_sessions_events",
                "agent_sessions_record",
                "agent_sessions_visibility",
                "agent_sessions_limit",
            },
        )

    def test_visibility_is_read_and_set_on_the_apps_project(self):
        read = self.call("agent_sessions_visibility", app="r1")
        changed = self.call("agent_sessions_limit", app="r1", visibility="owner")

        self.assertEqual(read, {"visibility": "project"})
        self.assertEqual(changed, {"visibility": "owner"})
        self.assertEqual(
            self.remote.calls,
            [("visibility", "p1"), ("limit", "p1", {"visibility": "owner"})],
        )

    def test_create_sends_only_what_is_given(self):
        self.call(
            "agent_sessions_create", app="r1", provider="codex", title="T", issue="7"
        )

        self.assertEqual(
            self.remote.calls,
            [
                (
                    "create",
                    "p1",
                    "a1",
                    {"provider": "codex", "title": "T", "issue": "7"},
                )
            ],
        )

    def test_list_get_update_and_close_reach_the_session(self):
        self.call("agent_sessions_list", app="r1", status="open", actor="me")
        self.call("agent_sessions_get", id="s1", app="r1")
        self.call("agent_sessions_update", id="s1", app="r1", status="waiting")
        closed = self.call(
            "agent_sessions_close", id="s1", app="r1", status="done", summary="S"
        )

        self.assertEqual(
            self.remote.calls,
            [
                ("list", "p1", "a1", "open", "me", None),
                ("get", "p1", "a1", "s1"),
                ("update", "p1", "a1", "s1", {"status": "waiting"}),
                ("close", "p1", "a1", "s1", {"status": "done", "summary": "S"}),
            ],
        )
        self.assertEqual(closed["status"], "done")

    def test_an_update_with_nothing_to_change_is_refused(self):
        with self.assertRaises(ToolError):
            self.call("agent_sessions_update", id="s1", app="r1")

    def test_the_timeline_is_read_and_a_note_recorded(self):
        self.call("agent_sessions_events", id="s1", app="r1")
        self.call(
            "agent_sessions_record", id="s1", app="r1", kind="note", title="Kept v1"
        )

        self.assertEqual(
            self.remote.calls,
            [
                ("events", "p1", "a1", "s1"),
                ("record", "p1", "a1", "s1", {"kind": "note", "title": "Kept v1"}),
            ],
        )

    def test_a_session_of_a_removed_app_is_reached_through_the_organization(self):
        from action_platform.core.exception import ActionPlatformError

        def gone(remote, app):
            raise ActionPlatformError(f"no app {app!r}: apps_list shows them")

        with unittest.mock.patch.object(agents, "app_in_project", gone):
            self.call(
                "agent_sessions_record", id="s1", app="r1", kind="note", title="Late"
            )
            self.call("agent_sessions_close", id="s1", app="r1", status="done")

        self.assertEqual(
            self.remote.calls,
            [
                ("record", None, None, "s1", {"kind": "note", "title": "Late"}),
                ("close", None, None, "s1", {"status": "done"}),
            ],
        )


class SessionPathTest(unittest.TestCase):
    def test_a_session_without_its_app_is_addressed_by_the_organization(self):
        from action_platform.remote.resources.agents import _one

        self.assertEqual(_one(None, None, "s1"), "agent-sessions/s1")
        self.assertEqual(
            _one("p1", "a1", "s1"), "projects/p1/apps/a1/agent-sessions/s1"
        )
