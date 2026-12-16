from __future__ import annotations

import unittest

import tomllib

from app.core.errors import Invalid
from app.services.workspace.links import check_links, links_of
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

APP = "/api/v1/projects/p1/apps/a1"
DECLARED = """
[links]
runbook = "https://wiki.example.com/runbooks/api"
docs = "https://docs.example.com/api"
logs = "https://logs.example.com/api"

[links.scopes.prod]
logs = "https://logs.example.com/api?env=prod"
metrics = "https://metrics.example.com/api?env=prod"
"""


class LinksParsingTest(unittest.TestCase):
    def test_reads_the_app_links_then_each_scope(self):
        found = links_of(tomllib.loads(DECLARED))

        self.assertEqual(
            [(link["kind"], link["scope"]) for link in found],
            [
                ("runbook", None),
                ("logs", None),
                ("docs", None),
                ("logs", "prod"),
                ("metrics", "prod"),
            ],
        )
        self.assertEqual(found[0]["url"], "https://wiki.example.com/runbooks/api")

    def test_nothing_declared_is_an_empty_list(self):
        self.assertEqual(links_of({}), [])
        self.assertEqual(links_of({"links": "nope"}), [])

    def test_a_link_that_is_not_http_is_left_out_when_reading(self):
        found = links_of(
            {
                "links": {
                    "runbook": "javascript:alert(1)",
                    "docs": "https://docs.example.com",
                    "logs": 3,
                }
            }
        )

        self.assertEqual([link["kind"] for link in found], ["docs"])

    def test_a_valid_table_passes_the_check(self):
        check_links(tomllib.loads(DECLARED))
        check_links({})

    def test_the_check_refuses_what_is_not_an_http_url(self):
        for data in (
            {"links": {"runbook": "javascript:alert(1)"}},
            {"links": {"docs": "ftp://example.com"}},
            {"links": {"logs": 7}},
            {"links": {"scopes": {"prod": {"metrics": "example.com"}}}},
        ):
            with self.assertRaises(Invalid, msg=str(data)):
                check_links(data)

    def test_the_check_refuses_unknown_kinds_and_shapes(self):
        for data in (
            {"links": "https://example.com"},
            {"links": {"wiki": "https://example.com"}},
            {"links": {"scopes": "prod"}},
            {"links": {"scopes": {"prod": "https://example.com"}}},
            {"links": {"scopes": {"prod": {"runbook": "https://example.com"}}}},
        ):
            with self.assertRaises(Invalid, msg=str(data)):
                check_links(data)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class AppLinksTest(GateCase):
    def setUp(self):
        super().setUp()
        self.register()

    def write(self, content: str):
        return self.client.put(
            f"{APP}/manifest", json={"content": content}, headers=self.h()
        )

    def detail(self) -> dict:
        return self.client.get(APP, headers=self.h()).json()

    def test_an_app_without_links_has_none(self):
        self.assertEqual(self.detail()["links"], [])

    def test_declared_links_come_with_the_app_detail(self):
        saved = self.write(DECLARED)

        self.assertEqual(saved.status_code, 200, saved.text)
        links = self.detail()["links"]
        self.assertEqual(len(links), 5)
        self.assertIn(
            {
                "kind": "metrics",
                "url": "https://metrics.example.com/api?env=prod",
                "scope": "prod",
            },
            links,
        )
        self.assertIn("[links]", saved.json()["content"])

    def test_a_link_that_is_not_http_is_refused(self):
        refused = self.write('[links]\nrunbook = "javascript:alert(1)"\n')

        self.assertEqual(refused.status_code, 400, refused.text)
        self.assertIn("links.runbook", refused.json()["detail"])
        self.assertEqual(self.detail()["links"], [])
