"""action_platform.remote.resources.hub: the paths and bodies of the hub calls, and a package arriving as a zip."""

from __future__ import annotations

import base64
import unittest

from action_platform.remote import client
from tests.core.test_destination import Server

ITEM = {
    "id": "i1",
    "kind": "skill",
    "scope": "organization",
    "slug": "pdf",
    "name": "PDF",
}
VERSION = {
    "id": "v1",
    "version": "1.0.0",
    "sha256": "a" * 64,
    "size": 3,
    "created_at": "2026-12-01T00:00:00",
}


class Recorded(client.Remote):
    def __init__(self) -> None:
        super().__init__("https://p.example", "tok")
        self.sent: list[tuple] = []
        self.answer: object = {}

    def _call(self, method, path, body=None, organization=None, timeout=60, **query):
        self.sent.append((method, path, body, organization, query))

        return self.answer


class HubCallsTest(unittest.TestCase):
    def setUp(self):
        self.remote = Recorded()

    def test_search_sends_only_the_filters_given(self):
        self.remote.answer = {"items": [ITEM]}

        found = self.remote.hub_items(kind="skill", q="pdf")

        self.assertEqual(found.items[0].slug, "pdf")
        method, path, _, _, query = self.remote.sent[0]
        self.assertEqual((method, path), ("GET", "hub/items"))
        self.assertEqual(query["kind"], "skill")
        self.assertEqual(query["q"], "pdf")

    def test_publish_sends_the_archive_as_base64_with_its_digest(self):
        self.remote.answer = {"version": VERSION, "report": {}}

        self.remote.hub_publish("i1", "1.0.0", b"zip", "d" * 64, ["claude"], "first")

        method, path, body, _, _ = self.remote.sent[0]
        self.assertEqual((method, path), ("POST", "hub/items/i1/versions"))
        self.assertEqual(base64.b64decode(body["content"]), b"zip")
        self.assertEqual(body["sha256"], "d" * 64)
        self.assertEqual(body["targets"], ["claude"])

    def test_yank_and_install_use_the_item_routes(self):
        self.remote.answer = {**VERSION, "yanked_at": "2026-12-02T00:00:00"}
        yanked = self.remote.hub_yank("i1", "1.0.0")
        plan = {
            "item_id": "i1",
            "slug": "pdf",
            "kind": "skill",
            "version": "1.0.0",
            "sha256": "a" * 64,
            "size": 3,
            "target": "claude",
            "files": ["SKILL.md"],
            "dry_run": True,
        }
        self.remote.answer = plan
        self.remote.hub_preview_install("i1", "claude")
        self.remote.hub_install("i1", "claude", "1.0.0")

        paths = [(m, p) for m, p, *_ in self.remote.sent]
        self.assertIsNotNone(yanked.yanked_at)
        self.assertEqual(
            paths,
            [
                ("POST", "hub/items/i1/versions/1.0.0/yank"),
                ("POST", "hub/items/i1/install:preview"),
                ("POST", "hub/items/i1/install"),
            ],
        )


class DownloadTest(unittest.TestCase):
    def test_a_zip_answer_keeps_its_bytes_and_digest(self):
        server = Server()
        self.addCleanup(server.close)
        path = "/api/v1/hub/items/i1/versions/1.0.0/download"
        server.routes[path] = (
            200,
            {"content-type": "application/zip", "x-content-sha256": "b" * 64},
            b"PK\x03\x04raw",
        )

        got = client.Remote(server.url, "tok").hub_download("i1", "1.0.0")

        self.assertEqual(got.content, b"PK\x03\x04raw")
        self.assertEqual(got.sha256, "b" * 64)


if __name__ == "__main__":
    unittest.main()
