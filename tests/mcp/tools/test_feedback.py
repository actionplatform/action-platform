"""`feedback_send`: the report reaches the platform as the agent wrote it, and the issue it became comes back."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from action_platform.core.exception import ActionPlatformError
from action_platform.remote.schemas import FeedbackSent
from tests.mcp.support import HAS_MCP

pytestmark = pytest.mark.skipif(not HAS_MCP, reason="mcp is not installed")


class FakeRemote:
    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.refusal: str | None = None

    def feedback_send(self, body: dict) -> FeedbackSent:
        if self.refusal:
            raise ActionPlatformError(self.refusal)

        self.sent.append(body)

        return FeedbackSent(number=7, url="https://github.com/acme/platform/issues/7")


def build(remote: Any):
    from action_platform.mcp.server import MCPServer
    from action_platform.mcp.tools import remote as remote_tools

    server = MCPServer("action-platform")
    remote_tools.register(server, remote)

    return server


def call(server, tool: str, **args: Any):
    result = asyncio.run(server.call_tool(tool, args))

    if result.structured_content:
        return result.structured_content.get("result", result.structured_content)

    return json.loads(result.content[0].text)


@pytest.fixture
def remote():
    return FakeRemote()


@pytest.fixture
def server(remote):
    return build(remote)


def test_the_report_is_sent_and_the_issue_comes_back(server, remote):
    answer = call(
        server,
        "feedback_send",
        kind="friction",
        title="Too many calls to read one run",
        what_happened="pipelines_runs then pipelines_logs then pipelines_get",
        tool_name="pipelines_logs",
    )

    assert answer["number"] == 7
    assert answer["url"].endswith("/issues/7")
    assert remote.sent == [
        {
            "kind": "friction",
            "title": "Too many calls to read one run",
            "what_happened": "pipelines_runs then pipelines_logs then pipelines_get",
            "expected": "",
            "tool": "pipelines_logs",
            "steps": "",
        }
    ]


def test_a_platform_that_does_not_file_says_so(server, remote):
    from mcp.server.mcpserver.exceptions import ToolError

    remote.refusal = "503: feedback is not enabled on this platform"

    with pytest.raises(ToolError) as error:
        call(
            server,
            "feedback_send",
            kind="bug",
            title="A tool answered wrongly",
            what_happened="it answered 500 with an empty body",
        )

    assert "feedback is not enabled" in str(error.value)


def test_an_unknown_kind_is_refused_before_anything_is_sent(server, remote):
    from mcp.server.mcpserver.exceptions import ToolError

    with pytest.raises(ToolError):
        call(
            server,
            "feedback_send",
            kind="rant",
            title="A tool answered wrongly",
            what_happened="it answered 500 with an empty body",
        )

    assert remote.sent == []
