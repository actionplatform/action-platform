"""action_platform.mcp.tools.remote.live: `live_status` reads, and nothing publishes."""

from __future__ import annotations

import unittest
from typing import Any

from action_platform.mcp.tools.remote import live
from action_platform.remote.schemas import LiveStatus
from tests.mcp.tools.test_agents import Tools


class FakeRemote:
    def __init__(self) -> None:
        self.calls: list[str | None] = []

    def live_status(self, organization) -> Any:
        self.calls.append(organization)

        return LiveStatus(
            can_publish=True,
            projects=[{"id": "p1", "name": "storefront", "enabled": True}],
        )


class LiveToolTest(unittest.TestCase):
    def setUp(self):
        self.tools = Tools()
        self.remote = FakeRemote()
        live.register(self.tools, self.remote)

    def test_it_exposes_the_status_and_not_the_push(self):
        self.assertEqual(set(self.tools.found), {"live_status"})

    def test_it_reads_whether_the_token_may_publish_and_who_shares(self):
        found = self.tools.found["live_status"](organization="acme")

        self.assertTrue(found.can_publish)
        self.assertEqual(found.projects[0].name, "storefront")
        self.assertEqual(self.remote.calls, ["acme"])
