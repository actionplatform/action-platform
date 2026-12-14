"""`action-platform events <verb>`: the organization's event stream, followed or polled."""

from __future__ import annotations

import json
import unittest
from unittest import mock

from typer.testing import CliRunner

from action_platform.cli.commands import events as events_cmd
from action_platform.cli.setup import app
from action_platform.remote.client import Remote
from action_platform.remote.schemas import PlatformEvent, PlatformEvents


def made(id: int, kind: str = "session.created") -> PlatformEvent:
    return PlatformEvent.model_validate(
        {
            "id": id,
            "kind": kind,
            "organization_id": "o1",
            "subject_id": f"s{id}",
            "title": f"event {id}",
            "created_at": "2026-12-01T10:00:00Z",
        }
    )


class EventsCommandsTest(unittest.TestCase):
    def setUp(self):
        self.remote = Remote("https://p.example", "t")
        patch = mock.patch.object(
            events_cmd.Remote, "from_credentials", return_value=self.remote
        )
        patch.start()
        self.addCleanup(patch.stop)

    def test_follow_prints_each_event_and_reconnects_after_the_last(self):
        rounds = iter(
            [
                [made(1), made(2, "deployment.updated")],
                [made(3)],
            ]
        )
        calls: list[int | None] = []

        def events(after, organization=None):
            calls.append(after)

            try:
                yield from next(rounds)
            except StopIteration:
                raise KeyboardInterrupt from None

        with mock.patch.object(self.remote, "events", side_effect=events):
            res = CliRunner().invoke(
                app, ["events", "follow", "--kind", "session", "--json"]
            )

        self.assertEqual(res.exit_code, 0, res.output)
        printed = [json.loads(line)["id"] for line in res.output.splitlines()]
        self.assertEqual(printed, [1, 3])
        self.assertEqual(calls, [None, 2, 3])

    def test_poll_prints_the_events_and_the_next_cursor(self):
        found = PlatformEvents(items=[made(7)], last_id=7)

        with mock.patch.object(self.remote, "poll_events", return_value=found) as poll:
            res = CliRunner().invoke(
                app, ["events", "poll", "--after", "6", "--wait", "2"]
            )

        self.assertEqual(res.exit_code, 0, res.output)
        self.assertIn("event 7", res.output)
        self.assertIn("--after 7", res.output)
        poll.assert_called_once_with(6, 2.0, None, None)
