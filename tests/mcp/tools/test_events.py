"""action_platform.mcp.tools.remote.events — `events_poll` reads the event stream in one bounded call."""

from __future__ import annotations

import unittest
from typing import Any

from action_platform.mcp.tools.remote import events
from action_platform.remote.schemas import PlatformEvents
from tests.mcp.tools.test_agents import Tools


class FakeRemote:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def poll_events(self, after, wait, kind, organization) -> Any:
        self.calls.append((after, wait, kind, organization))

        return PlatformEvents(items=[], last_id=after)


class EventsToolTest(unittest.TestCase):
    def setUp(self):
        self.tools = Tools()
        self.remote = FakeRemote()
        events.register(self.tools, self.remote)

    def test_it_reads_session_events_by_default(self):
        found = self.tools.found["events_poll"](after=3)

        self.assertEqual(found.last_id, 3)
        self.assertEqual(self.remote.calls, [(3, 0.0, "session", None)])

    def test_an_empty_kind_reads_every_kind(self):
        self.tools.found["events_poll"](kind="", wait=5, organization="acme")

        self.assertEqual(self.remote.calls, [(None, 5, None, "acme")])
