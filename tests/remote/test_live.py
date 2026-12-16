"""The Live client: a batch pushed to the platform and the state of the publisher's link."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.remote.client import Remote

BATCH = {
    "machine": {"id": "6f1c-acme", "name": "acme-laptop"},
    "events": [
        {
            "seq": 1,
            "type": "machine.heartbeat",
            "at": "2026-12-16T19:48:29Z",
            "data": {"running_tasks": 0, "active_routines": 0},
        }
    ],
}


class LiveTest(unittest.TestCase):
    def setUp(self):
        self.remote = Remote("https://p.example", "t")
        self.sent: list[tuple] = []

    def answer(self, value):
        def call(method, path, body=None, organization=None, **_):
            self.sent.append((method, path, body, organization))

            return value

        patch = mock.patch.object(self.remote, "_call", side_effect=call)
        patch.start()
        self.addCleanup(patch.stop)

    def test_push_sends_the_batch_and_reads_the_outcome(self):
        self.answer(
            {
                "accepted": 1,
                "duplicates": 0,
                "rejected": [{"seq": 2, "reason": "sharing_off"}],
                "last_seq": 2,
            }
        )

        result = self.remote.live_push(BATCH)

        self.assertEqual(self.sent, [("POST", "live/events", BATCH, None)])
        self.assertEqual(result.accepted, 1)
        self.assertEqual(result.rejected[0].reason, "sharing_off")
        self.assertEqual(result.last_seq, 2)

    def test_status_reads_whether_the_account_may_publish(self):
        self.answer(
            {
                "can_publish": True,
                "projects": [{"id": "p1", "name": "Web", "enabled": True}],
            }
        )

        status = self.remote.live_status("acme")

        self.assertEqual(self.sent, [("GET", "live/status", None, "acme")])
        self.assertTrue(status.can_publish)
        self.assertEqual([p.name for p in status.projects], ["Web"])
