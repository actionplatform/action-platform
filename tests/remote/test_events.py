"""The event stream client: Server-Sent Events parsed into events, followed or read in one bounded poll."""

from __future__ import annotations

import io
import unittest
from unittest import mock

from action_platform.remote import client
from action_platform.remote.client import Remote
from action_platform.remote.resources.events import frames, matches
from action_platform.remote.schemas import PlatformEvent


def event(id: int, kind: str = "session.created") -> str:
    return (
        f'{{"id": {id}, "kind": "{kind}", "organization_id": "o1", "project_id": "p1", '
        f'"app_id": "a1", "subject_id": "s{id}", "status": "running", "title": "t", '
        f'"created_at": "2026-12-01T10:00:00Z"}}'
    )


def block(id: int, kind: str = "session.created") -> list[str]:
    return [f"id: {id}", f"event: {kind}", f"data: {event(id, kind)}", ""]


class FramesTest(unittest.TestCase):
    def test_data_lines_become_one_frame_per_event(self):
        lines = ["retry: 3000", "", *block(1), ": keep-alive", "", *block(2)]

        self.assertEqual([f[7:8] for f in frames(lines)], ["1", "2"])

    def test_a_kind_matches_its_subject_or_itself(self):
        closed = PlatformEvent.model_validate_json(event(1, "session.closed"))

        self.assertTrue(matches(closed, None))
        self.assertTrue(matches(closed, "session"))
        self.assertTrue(matches(closed, "session.closed"))
        self.assertFalse(matches(closed, "sessions"))
        self.assertFalse(matches(closed, "deployment"))


class PollTest(unittest.TestCase):
    def setUp(self):
        self.remote = Remote("https://p.example", "t")
        self.sent: list[tuple] = []

        def stream(path, organization=None, timeout=0.0, **query):
            self.sent.append((path, organization, timeout, query))

            return iter([*block(4), *block(5, "deployment.updated"), *block(6)])

        patch = mock.patch.object(self.remote, "_stream", side_effect=stream)
        patch.start()
        self.addCleanup(patch.stop)

    def test_without_wait_it_reads_what_is_stored(self):
        found = self.remote.poll_events(3, kind="session")

        self.assertEqual([e.id for e in found.items], [4, 6])
        self.assertEqual(found.last_id, 6)
        self.assertEqual(
            self.sent, [("events/stream", None, 1.0, {"after": 3, "follow": "false"})]
        )

    def test_the_wait_is_capped_and_follows(self):
        found = self.remote.poll_events(None, wait=60, organization="acme")

        self.assertEqual(len(found.items), 3)
        self.assertEqual(self.sent[0][1:3], ("acme", 10.0))
        self.assertEqual(self.sent[0][3]["follow"], "true")

    def test_nothing_new_keeps_the_cursor(self):
        with mock.patch.object(self.remote, "_stream", return_value=iter([])):
            found = self.remote.poll_events(9)

        self.assertEqual((found.items, found.last_id), ([], 9))


class LinesTest(unittest.TestCase):
    def test_the_stream_sends_the_token_and_asks_for_events(self):
        seen = {}

        def urlopen(req, timeout=None):
            seen.update(req.headers, timeout=timeout, url=req.full_url)

            return io.BytesIO("\n".join(block(1)).encode() + b"\n")

        remote = Remote("https://p.example", "secret-token")

        with mock.patch.object(client.destination, "urlopen", side_effect=urlopen):
            found = list(remote.events(0, follow=False, organization="acme"))

        self.assertEqual([e.id for e in found], [1])
        self.assertEqual(seen["Accept"], "text/event-stream")
        self.assertEqual(seen["Authorization"], "Bearer secret-token")
        self.assertEqual(seen["X-organization"], "acme")
        self.assertEqual(
            seen["url"], "https://p.example/api/v1/events/stream?after=0&follow=false"
        )

    def test_a_quiet_stream_ends_instead_of_failing(self):
        class Quiet(io.BytesIO):
            def __iter__(self):
                yield from (f"{line}\n".encode() for line in block(1))
                raise TimeoutError

        remote = Remote("https://p.example", "t")

        with mock.patch.object(client.destination, "urlopen", return_value=Quiet()):
            found = list(remote.events(0))

        self.assertEqual([e.id for e in found], [1])
