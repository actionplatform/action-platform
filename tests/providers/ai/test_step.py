"""One tool-calling turn: Grok maps the conversation and the tools to xAI function calling, the fake provider replays a script, a provider without tool calling refuses."""

from __future__ import annotations

import sys
import types
from typing import Any, ClassVar

import pytest

from action_platform.abc.ai import (
    AIMessage,
    AIProvider,
    AIProviderError,
    AIRequest,
    AIResult,
    AIStep,
    AITool,
    AIToolCall,
    T,
)
from action_platform.providers.ai import FakeProvider, GrokProvider

TOOLS = [
    AITool(
        "read_file",
        "Read a file.",
        {"type": "object", "properties": {"path": {"type": "string"}}},
    )
]
CONVERSATION = [
    AIMessage("system", "You fix code."),
    AIMessage("user", "Fix the test."),
    AIMessage("assistant", "", (AIToolCall("c1", "read_file", '{"path": "a.py"}'),)),
    AIMessage("tool", "1\tprint(1)", tool_call_id="c1"),
]


class Enum:
    def __init__(self, **values: int) -> None:
        vars(self).update(values)


class Message:
    def __init__(self, role: Any = None, content: Any = None, **kwargs: Any) -> None:
        self.role = role
        self.content = content
        self.tool_calls: list[Any] = []


class FunctionCall:
    def __init__(self, name: str = "", arguments: str = "") -> None:
        self.name = name
        self.arguments = arguments


class ToolCall:
    def __init__(self, id: str = "", type: int = 0, function: Any = None) -> None:
        self.id = id
        self.type = type
        self.function = function


class Usage:
    prompt_tokens = 30
    completion_tokens = 10
    reasoning_tokens = 0


class Response:
    def __init__(
        self,
        content: str = "",
        calls: list[Any] | None = None,
        finish: str = "REASON_STOP",
    ) -> None:
        self.content = content
        self.tool_calls = calls or []
        self.finish_reason = finish
        self.usage = Usage()


class Chat:
    def __init__(self, answer: Any) -> None:
        self.answer = answer

    def sample(self) -> Any:
        if isinstance(self.answer, Exception):
            raise self.answer

        return self.answer


class Client:
    def __init__(self, answers: list[Any]) -> None:
        self.answers = list(answers)
        self.calls: list[dict[str, Any]] = []
        self.chat = self

    def create(self, **kwargs: Any) -> Chat:
        self.calls.append(kwargs)

        return Chat(self.answers.pop(0))


class RpcError(Exception):
    def __init__(self, status: str) -> None:
        super().__init__(status)
        self.status = status

    def code(self) -> Any:
        return types.SimpleNamespace(name=self.status)


@pytest.fixture(autouse=True)
def xai_sdk(monkeypatch: pytest.MonkeyPatch) -> None:
    package = types.ModuleType("xai_sdk")
    chat = types.ModuleType("xai_sdk.chat")
    proto = types.ModuleType("xai_sdk.proto")
    pb2 = types.ModuleType("xai_sdk.proto.chat_pb2")
    vars(pb2).update(
        Message=Message,
        ToolCall=ToolCall,
        FunctionCall=FunctionCall,
        MessageRole=Enum(ROLE_ASSISTANT=2),
        ToolCallType=Enum(
            TOOL_CALL_TYPE_INVALID=0,
            TOOL_CALL_TYPE_CLIENT_SIDE_TOOL=1,
            TOOL_CALL_TYPE_WEB_SEARCH_TOOL=2,
        ),
    )
    vars(chat).update(
        system=lambda text: ("system", text),
        user=lambda text: ("user", text),
        assistant=lambda text: Message("assistant", text),
        tool_result=lambda text, call_id=None: ("tool", text, call_id),
        tool=lambda name, description, parameters: (
            "tool",
            name,
            description,
            parameters,
        ),
    )
    vars(proto).update(chat_pb2=pb2)
    vars(package).update(chat=chat, proto=proto)

    for name, module in {
        "xai_sdk": package,
        "xai_sdk.chat": chat,
        "xai_sdk.proto": proto,
        "xai_sdk.proto.chat_pb2": pb2,
    }.items():
        monkeypatch.setitem(sys.modules, name, module)


def grok(answers: list[Any]) -> tuple[GrokProvider, Client]:
    client = Client(answers)

    return GrokProvider(client=client, sleep=lambda _: None), client


def call(id: str, name: str, arguments: str, type: int = 1) -> ToolCall:
    return ToolCall(id, type, FunctionCall(name, arguments))


def test_grok_sends_the_conversation_and_the_tools():
    provider, client = grok([Response("done")])

    step = provider.step(CONVERSATION, TOOLS, max_output=900, effort="high")
    sent = client.calls[0]
    messages = sent["messages"]

    assert sent["tools"] == [("tool", "read_file", "Read a file.", TOOLS[0].parameters)]
    assert sent["tool_choice"] == "auto"
    assert sent["max_tokens"] == 900
    assert sent["reasoning_effort"] == "high"
    assert messages[0] == ("system", "You fix code.")
    assert messages[1] == ("user", "Fix the test.")
    assert messages[2].role == 2
    assert [
        (c.id, c.type, c.function.name, c.function.arguments)
        for c in messages[2].tool_calls
    ] == [("c1", 1, "read_file", '{"path": "a.py"}')]
    assert messages[3] == ("tool", "1\tprint(1)", "c1")
    assert step.text == "done"
    assert step.tool_calls == ()
    assert step.usage.total == 40


def test_grok_answers_the_client_side_calls_only():
    provider, _ = grok(
        [
            Response(
                "",
                [
                    call("a", "read_file", '{"path": "x"}'),
                    call("b", "web_search", "{}", type=2),
                ],
                "REASON_TOOL_CALLS",
            )
        ]
    )

    step = provider.step(CONVERSATION[:2], TOOLS)

    assert step.tool_calls == (AIToolCall("a", "read_file", '{"path": "x"}'),)
    assert step.provider == "xai"
    assert step.model == "grok-4.7"


def test_grok_without_tools_sends_none():
    provider, client = grok([Response("hi")])

    provider.step(CONVERSATION[:2], [])

    assert "tools" not in client.calls[0]


def test_grok_an_empty_turn_is_a_refusal():
    provider, _ = grok([Response("")])

    with pytest.raises(AIProviderError) as raised:
        provider.step(CONVERSATION[:2], TOOLS)

    assert raised.value.reason == "refused"


def test_grok_a_cut_turn_is_too_large():
    provider, _ = grok([Response("", finish="REASON_MAX_LEN")])

    with pytest.raises(AIProviderError) as raised:
        provider.step(CONVERSATION[:2], TOOLS)

    assert raised.value.reason == "too_large"


def test_grok_retries_a_turn_when_rate_limited():
    provider, client = grok([RpcError("RESOURCE_EXHAUSTED"), Response("ok")])

    assert provider.step(CONVERSATION[:2], TOOLS).text == "ok"
    assert len(client.calls) == 2


def test_grok_never_retries_a_bad_key():
    provider, client = grok([RpcError("UNAUTHENTICATED"), Response("ok")])

    with pytest.raises(AIProviderError) as raised:
        provider.step(CONVERSATION[:2], TOOLS)

    assert raised.value.reason == "auth"
    assert len(client.calls) == 1


def test_fake_replays_its_script_and_records_what_it_was_sent():
    fake = FakeProvider()
    fake.steps = [fake.call("read_file", path="a.py"), fake.say("all good")]

    first = fake.step(CONVERSATION[:2], TOOLS)
    second = fake.step(CONVERSATION, TOOLS)

    assert first.tool_calls == (AIToolCall("call-1", "read_file", '{"path": "a.py"}'),)
    assert second.text == "all good"
    assert fake.conversations == [CONVERSATION[:2], CONVERSATION]
    assert fake.tools == [TOOLS, TOOLS]


def test_fake_raises_a_scripted_error_and_fails_with_no_step_left():
    fake = FakeProvider(steps=[AIProviderError("slow", "timeout")])

    with pytest.raises(AIProviderError) as raised:
        fake.step(CONVERSATION[:2], TOOLS)

    assert raised.value.reason == "timeout"

    with pytest.raises(AIProviderError):
        fake.step(CONVERSATION[:2], TOOLS)


def test_a_provider_without_tool_calling_refuses():
    class Plain(AIProvider):
        name: ClassVar[str] = "plain"

        def generate(self, request: AIRequest, schema: type[T]) -> AIResult[T]:
            raise NotImplementedError

    with pytest.raises(AIProviderError) as raised:
        Plain().step(CONVERSATION[:2], TOOLS)

    assert raised.value.reason == "refused"


def test_a_step_is_an_assistant_message():
    step = AIStep("text", (AIToolCall("c", "finish", "{}"),), "fake", "fake-1")

    assert step.message() == AIMessage("assistant", "text", step.tool_calls)
