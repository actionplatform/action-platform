"""Every concept page of the docs is a resource on both servers, listed by `capabilities` and linked from the tools that rely on it."""

import asyncio
import unittest
from pathlib import Path

from action_platform.remote.client import Remote
from tests.mcp.support import HAS_MCP

if HAS_MCP:
    from action_platform.mcp import catalog, concepts, server

ROOT = Path(__file__).resolve().parents[2]
PAGES = sorted((ROOT / "docs").glob("concept_*.md"))


def topic(page: Path) -> str:
    return page.stem.removeprefix("concept_").replace("_", "-")


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class ConceptResourcesTest(unittest.TestCase):
    def setUp(self):
        self.original = Remote.from_credentials
        Remote.from_credentials = classmethod(lambda cls, s=None: Remote.__new__(cls))
        self.servers = {"local": server.build(None), "remote": server.build("")}

    def tearDown(self):
        Remote.from_credentials = self.original

    def test_there_are_concept_pages(self):
        self.assertGreaterEqual(len(PAGES), 10)

    def test_every_concept_page_is_a_resource_on_each_server(self):
        for label, mcp in self.servers.items():
            served = {str(r.uri) for r in asyncio.run(mcp.list_resources())}

            for page in PAGES:
                with self.subTest(server=label, page=page.name):
                    self.assertIn(f"mcp://docs/{topic(page)}", served)

    def test_a_resource_answers_the_page(self):
        result = asyncio.run(self.servers["remote"].read_resource("mcp://docs/freezes"))

        self.assertEqual(
            result[0].content,
            (ROOT / "docs" / "concept_freezes.md").read_text(encoding="utf-8"),
        )

    def test_capabilities_indexes_every_concept_page(self):
        for label, mcp in self.servers.items():
            described = catalog.describe(
                [t for t in catalog.registered(mcp)], include_deprecated=False
            )
            indexed = {row["topic"]: row for row in described["docs"]}

            for page in PAGES:
                with self.subTest(server=label, page=page.name):
                    self.assertIn(topic(page), indexed)
                    self.assertEqual(
                        indexed[topic(page)]["uri"], f"mcp://docs/{topic(page)}"
                    )
                    self.assertTrue(indexed[topic(page)]["title"])

    def test_a_tool_links_the_page_it_relies_on(self):
        described = catalog.describe(catalog.registered(self.servers["remote"]))
        tools = {t["name"]: t for d in described["domains"] for t in d["tools"]}

        self.assertEqual(tools["deployments_freezes"]["docs"], "mcp://docs/freezes")
        self.assertEqual(tools["deployments_approvals"]["docs"], "mcp://docs/approvals")
        self.assertEqual(tools["scopes_list"]["docs"], "mcp://docs/scopes")

    def test_every_link_names_a_page_that_exists(self):
        for name, target in {**concepts.BY_RESOURCE, **concepts.BY_TOOL}.items():
            with self.subTest(link=name):
                self.assertIn(target, concepts.pages())

    def test_a_missing_page_is_missing_from_the_index(self):
        pages = concepts.pages()
        concepts.pages.cache_clear()
        original = concepts.ROOT

        try:
            concepts.ROOT = ROOT / "nowhere"
            concepts.pages.cache_clear()

            self.assertEqual(concepts.index(), [])
        finally:
            concepts.ROOT = original
            concepts.pages.cache_clear()

        self.assertEqual(concepts.pages(), pages)


if __name__ == "__main__":
    unittest.main()
