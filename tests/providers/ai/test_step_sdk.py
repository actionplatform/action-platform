"""The conversation becomes real xAI messages when the SDK is installed: tool calls kept on the assistant turn, results tied to their call."""

from __future__ import annotations

import pytest

from action_platform.abc.ai import AIMessage, AIToolCall
from action_platform.providers.ai.xai import to_messages

chat_pb2 = pytest.importorskip("xai_sdk.proto").chat_pb2


def test_tool_calls_and_results_map_to_xai_messages():
    messages = to_messages(
        [
            AIMessage("system", "s"),
            AIMessage("user", "u"),
            AIMessage(
                "assistant", "", (AIToolCall("c1", "read_file", '{"path": "a"}'),)
            ),
            AIMessage("assistant", "thinking", (AIToolCall("c2", "finish", "{}"),)),
            AIMessage("tool", "result", tool_call_id="c1"),
        ]
    )

    assert [m.role for m in messages] == [
        chat_pb2.MessageRole.ROLE_SYSTEM,
        chat_pb2.MessageRole.ROLE_USER,
        chat_pb2.MessageRole.ROLE_ASSISTANT,
        chat_pb2.MessageRole.ROLE_ASSISTANT,
        chat_pb2.MessageRole.ROLE_TOOL,
    ]
    call = messages[2].tool_calls[0]
    assert (call.id, call.function.name, call.function.arguments) == (
        "c1",
        "read_file",
        '{"path": "a"}',
    )
    assert call.type == chat_pb2.ToolCallType.TOOL_CALL_TYPE_CLIENT_SIDE_TOOL
    assert messages[3].content[0].text == "thinking"
    assert messages[4].tool_call_id == "c1"
