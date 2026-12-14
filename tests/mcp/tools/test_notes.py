"""action_platform.mcp.tools.remote.notes — the context tools reach the app's or the project's entries with the expected calls."""

from __future__ import annotations

import unittest
import unittest.mock
from typing import Any

from action_platform.mcp.annotations import ToolError
from action_platform.mcp.tools.remote import notes
from action_platform.remote.schemas import AppRef, ProjectRow

ENTRY = {
    "id": "e1",
    "app_id": "a1",
    "title": "Deploy notes",
    "body": "Run the migrations first.",
    "tags": ["ops"],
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

    def projects(self, organization=None):
        return [
            ProjectRow.model_validate(
                {"id": "p1", "name": "Web", "slug": "web", "apps": []}
            )
        ]

    def context_entries(self, project, app=None, q=None, tag=None, organization=None):
        self.calls.append(("list", project, app, q, tag))

        return {"items": [ENTRY], "can_write": True, "can_delete": False}

    def context_entry(self, project, entry, app=None, organization=None):
        self.calls.append(("get", project, entry, app))

        return ENTRY

    def create_context_entry(self, project, body, app=None, organization=None):
        self.calls.append(("create", project, body, app))

        return ENTRY

    def update_context_entry(self, project, entry, body, app=None, organization=None):
        self.calls.append(("update", project, entry, body, app))

        return ENTRY

    def delete_context_entry(self, project, entry, app=None, organization=None):
        self.calls.append(("delete", project, entry, app))

    def context_proposals(self, project, app, organization=None):
        self.calls.append(("proposals", project, app))

        return {"items": [{**ENTRY, "state": "proposed"}], "can_write": True}

    def save_context_proposal(self, project, app, entry, body, organization=None):
        self.calls.append(("save", project, app, entry, body))

        return ENTRY

    def discard_context_proposal(self, project, app, entry, organization=None):
        self.calls.append(("discard", project, app, entry))


class NotesToolsTest(unittest.TestCase):
    def setUp(self):
        self.remote = FakeRemote()
        self.tools = Tools()
        self.found = unittest.mock.patch.object(
            notes,
            "app_in_project",
            lambda remote, app: (
                ProjectRow.model_validate(
                    {"id": "p1", "name": "Web", "slug": "web", "apps": []}
                ),
                AppRef.model_validate({"id": "a1", "registry_id": app, "name": "demo"}),
            ),
        )
        self.found.start()
        self.addCleanup(self.found.stop)
        notes.register(self.tools, self.remote)

    def call(self, name: str, **args: Any) -> Any:
        return self.tools.found[name](**args)

    def test_every_operation_is_a_tool(self):
        self.assertEqual(
            set(self.tools.found),
            {
                "context_list",
                "context_get",
                "context_search",
                "context_create",
                "context_update",
                "context_delete",
                "context_add",
                "context_edit",
                "context_remove",
                "context_proposals",
                "context_save",
                "context_discard",
            },
        )

    def test_list_and_search_read_the_app_entries(self):
        self.call("context_list", app="r1", tag="ops")
        self.call("context_search", query="deploy", app="r1")

        self.assertEqual(
            self.remote.calls,
            [("list", "p1", "a1", None, "ops"), ("list", "p1", "a1", "deploy", None)],
        )

    def test_a_project_is_read_by_slug(self):
        self.call("context_list", project="web")

        self.assertEqual(self.remote.calls, [("list", "p1", None, None, None)])

    def test_app_or_project_is_required_and_not_both(self):
        for args in ({}, {"app": "r1", "project": "web"}):
            with self.subTest(args=args), self.assertRaises(ToolError):
                self.call("context_list", **args)

    def test_create_update_and_delete_send_what_changes(self):
        self.call("context_create", title="T", app="r1")
        self.call("context_update", id="e1", body="new", app="r1")
        removed = self.call("context_delete", id="e1", project="web")

        self.assertEqual(
            self.remote.calls,
            [
                ("create", "p1", {"title": "T", "body": "", "tags": []}, "a1"),
                ("update", "p1", "e1", {"body": "new"}, "a1"),
                ("delete", "p1", "e1", None),
            ],
        )
        self.assertEqual(removed.removed, ["e1"])

    def test_the_old_names_still_answer(self):
        self.call("context_add", title="T", app="r1")
        self.call("context_edit", id="e1", body="new", app="r1")
        removed = self.call("context_remove", id="e1", project="web")

        self.assertEqual(
            [call[0] for call in self.remote.calls], ["create", "update", "delete"]
        )
        self.assertEqual(removed.removed, ["e1"])

    def test_an_edit_with_nothing_to_change_is_refused(self):
        with self.assertRaises(ToolError):
            self.call("context_update", id="e1", app="r1")

    def test_proposals_are_saved_or_discarded_only_on_a_call(self):
        self.call("context_proposals", app="r1")
        self.call("context_save", id="e1", app="r1", title="Kept")
        self.call("context_discard", id="e2", app="r1")

        self.assertEqual(
            self.remote.calls,
            [
                ("proposals", "p1", "a1"),
                ("save", "p1", "a1", "e1", {"title": "Kept"}),
                ("discard", "p1", "a1", "e2"),
            ],
        )
