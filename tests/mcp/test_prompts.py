"""action_platform.mcp.prompts — each prompt names its tools in order and stops before anything irreversible."""

from __future__ import annotations

import asyncio
import re
import unittest

from action_platform.core.operations import LEGACY_MCP
from action_platform.remote.client import Remote
from tests.mcp.support import HAS_MCP, McpCase

LEGACY_NAMES = sorted(
    {
        old
        for olds in LEGACY_MCP.values()
        for old in olds
        if "_" in old or old == "whoami"
    },
    key=len,
    reverse=True,
)
LEGACY = re.compile(r"(?<![\w.])(" + "|".join(LEGACY_NAMES) + r")(?!\w)")


def rendered(server) -> dict[str, str]:
    """Every prompt of the server, rendered with a placeholder for each argument."""
    texts = {}

    for prompt in asyncio.run(server.list_prompts()):
        args = {a.name: "x" for a in prompt.arguments or [] if a.required}
        result = asyncio.run(server.get_prompt(prompt.name, args))
        texts[prompt.name] = "\n".join(m.content.text for m in result.messages)

    return texts


class PromptsTest(McpCase):
    def test_prompts_exposed(self):
        names = {p.name for p in asyncio.run(self.server.list_prompts())}

        self.assertEqual(
            names,
            {
                "new_service",
                "ship_feature",
                "cut_release",
                "deploy_project",
                "adopt_repository",
                "fix_gitflow",
            },
        )

    def test_new_service_pushes_last_and_only_on_yes(self):
        text = self.prompt(
            "new_service", name="orders", stack="python", cloud="aws/lambda"
        )

        self.assertLess(text.index("templates_list"), text.index("projects_init"))
        self.assertLess(text.index("projects_init"), text.index("projects_push"))
        self.assertIn("Never call projects_push in the same turn", text)

    def test_ship_feature_audits_before_pull_request(self):
        text = self.prompt("ship_feature", issue="42")

        self.assertLess(text.index("branches_start"), text.index("branches_audit"))
        self.assertLess(
            text.index("branches_audit"), text.index("pull_requests_propose")
        )
        self.assertLess(
            text.index("pull_requests_propose"), text.index("pull_requests_open")
        )

    def test_cut_release_previews_and_explains_rc(self):
        text = self.prompt("cut_release", level="minor")

        self.assertIn("dry_run=true", text)
        self.assertIn("dry_run=false", text)
        self.assertIn("rc.N", text)

    def test_deploy_preflights_then_confirms(self):
        text = self.prompt("deploy_project")

        self.assertLess(text.index("dry_run=true"), text.index("wait for a yes"))
        self.assertLess(text.index("wait for a yes"), text.index("dry_run=false"))
        self.assertIn("diagnose", text)

    def test_no_local_prompt_names_a_legacy_tool(self):
        for name, text in rendered(self.server).items():
            with self.subTest(prompt=name):
                self.assertEqual(LEGACY.findall(text), [])

    def test_the_local_prompts_name_the_resource_tools(self):
        text = self.prompt("ship_feature", issue="42")

        for tool in ("branches_start", "branches_audit", "pull_requests_propose"):
            self.assertIn(tool, text)


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class RemotePromptsTest(unittest.TestCase):
    def setUp(self):
        self.original = Remote.from_credentials
        Remote.from_credentials = classmethod(lambda cls, s=None: Remote.__new__(cls))

    def tearDown(self):
        Remote.from_credentials = self.original

    def test_no_remote_prompt_or_instruction_names_a_legacy_tool(self):
        from action_platform.mcp import server

        built = server.build("")
        texts = {**rendered(built), "instructions": built.instructions or ""}

        for name, text in texts.items():
            with self.subTest(prompt=name):
                self.assertEqual(LEGACY.findall(text), [])

    def test_no_local_instruction_names_a_legacy_tool(self):
        from action_platform.mcp import server

        self.assertEqual(LEGACY.findall(server.build().instructions or ""), [])

    def test_every_tool_a_remote_prompt_names_exists_on_the_remote_server(self):
        import asyncio

        from action_platform.core.operations import OPERATIONS, RESOURCES, resource_of
        from action_platform.mcp import server

        built = server.build("")
        tools = {t.name for t in asyncio.run(built.list_tools())}
        named = set(
            re.findall(r"\b[a-z]+(?:_[a-z]+)+\b", "\n".join(rendered(built).values()))
        )

        for name in sorted(named):
            if resource_of(name) in RESOURCES and name in OPERATIONS:
                with self.subTest(tool=name):
                    self.assertIn(name, tools)

    def test_the_remote_prompts_cover_access_members_security_holds_ci_and_delivery(
        self,
    ):
        from action_platform.mcp import server

        names = set(rendered(server.build("")))

        self.assertLessEqual(
            {
                "review_access",
                "manage_members",
                "fix_vulnerabilities",
                "unblock",
                "fix_ci",
                "delivery_review",
            },
            names,
        )
