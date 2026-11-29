from __future__ import annotations

import asyncio
import unittest
from functools import cache
from unittest import mock

from action_platform.core.flow import gitflow
from action_platform.mcp.tools.remote.since import SINCE, older
from app.services.briefs import MIN_CLIENT_VERSION, Brief, compact, fence, plural
from app.services.security.prompt import FixPrompt

try:
    from action_platform.mcp.server import MCPServer
except ImportError:
    MCPServer = None


@cache
def registered_tools() -> frozenset[str]:
    from action_platform.mcp.tools import remote as remote_tools
    from action_platform.remote.client import Remote

    server = MCPServer("action-platform")
    remote_tools.register(server, Remote("http://testserver", "token"))

    return frozenset(t.name for t in asyncio.run(server.list_tools()))


class ToolsExist:
    def assertToolsExist(self, tools: set[str]) -> None:
        missing = set(tools) - registered_tools()

        self.assertFalse(missing, f"briefs name tools that do not exist: {missing}")

        late = {
            t: SINCE.get(t, "unknown")
            for t in tools
            if t not in SINCE or older(MIN_CLIENT_VERSION, SINCE[t])
        }

        self.assertFalse(
            late,
            f"briefs name tools newer than MIN_CLIENT_VERSION {MIN_CLIENT_VERSION}: {late}",
        )


class BriefTest(unittest.TestCase):
    def test_sections_in_order_and_empty_ones_dropped(self):
        brief = Brief("Do it", gitflow.Rules())
        brief.goal("Ship it.")
        brief.facts("Nothing", [])
        brief.facts("Kept", [], keep=True)
        brief.context("Why.", "")
        brief.verification("- check")
        brief.checklist("one", "two")

        self.assertEqual(
            brief.markdown(),
            "# Do it\n\n## Goal\n\nShip it.\n\n## Kept\n\n## Context\n\nWhy.\n\n"
            "## Verification\n\n- check\n\n## Final checklist\n\n- [ ] one\n- [ ] two\n",
        )

    def test_gitflow_comes_from_the_rules(self):
        class Narrow(gitflow.Rules):
            kinds = {"feature", "bugfix"}
            protected = {"trunk"}

        text = (
            Brief("x", Narrow())
            .gitflow(
                issue="One issue.",
                kinds=("chore", "bugfix"),
                purpose="fixes",
                example="bugfix/1-x",
                base="Base: `main`.",
                commit="Use `fix: x`",
                pr="Open the PR.",
            )
            .markdown()
        )

        self.assertIn("with kind `bugfix` for fixes", text)
        self.assertIn("Allowed kinds: bugfix, feature.", text)
        self.assertIn("Never commit directly to `trunk`.", text)
        self.assertIn("Use `fix: x`; one commit per concern.", text)
        self.assertIn("No attribution lines", text)

    def test_platform_records_the_tools_it_names(self):
        brief = Brief("x", gitflow.Rules()).platform([("job_logs", "read the log")])

        self.assertEqual(brief.tools, {"job_logs"})
        self.assertIn("- `job_logs`: read the log", brief.markdown())
        self.assertIn("dry_run=false", brief.markdown())

    def test_fence_outlasts_backticks_in_the_text(self):
        self.assertEqual(fence("a ``` b"), ["````text", "a ``` b", "````"])
        self.assertEqual(compact("a\n  b"), "a b")
        self.assertEqual(plural(2, "app"), "2 apps")


@unittest.skipUnless(MCPServer, "mcp is not installed")
class BriefToolsTest(ToolsExist, unittest.TestCase):
    def test_the_security_brief_names_only_registered_tools(self):
        brief = Brief("x", gitflow.Rules())
        FixPrompt(None)._verify(brief)

        self.assertEqual(brief.tools, {"scan_project_security"})
        self.assertToolsExist(brief.tools)

    def test_the_security_rules_name_registered_tools(self):
        brief = Brief("x", gitflow.Rules())
        FixPrompt(None)._rules(brief, {})

        self.assertEqual(brief.tools, {"create_issue", "start_branch"})
        self.assertToolsExist(brief.tools)

    def test_the_security_brief_starts_with_the_platform_fix_pull_request(self):
        brief = Brief("x", gitflow.Rules())
        FixPrompt(None)._platform(brief, [{"id": "CVE-1"}])

        self.assertEqual(brief.tools, {"open_security_fix_pr", "job_status"})
        self.assertToolsExist(brief.tools)

    def test_nothing_to_fix_names_no_platform_tool(self):
        brief = Brief("x", gitflow.Rules())
        FixPrompt(None)._platform(brief, [])

        self.assertEqual(brief.tools, set())

    def test_an_unknown_tool_is_caught(self):
        with self.assertRaises(AssertionError):
            self.assertToolsExist({"no_such_tool"})

    def test_a_tool_newer_than_the_minimum_client_is_caught(self):
        newer = {"whoami": "999.0.0"}

        with mock.patch.dict(SINCE, newer), self.assertRaises(AssertionError):
            self.assertToolsExist({"whoami"})
