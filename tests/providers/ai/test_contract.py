"""Every built-in AI provider passes the provider contract."""

from __future__ import annotations

import sys
import types
from typing import Any

import pytest

from action_platform.abc.ai import AIProviderError, Reason
from action_platform.providers.ai import FakeProvider, GrokProvider
from action_platform.testing.ai import REQUEST, AIProviderContract, Answer

CODES = {
    "auth": "UNAUTHENTICATED",
    "rate_limit": "RESOURCE_EXHAUSTED",
    "timeout": "DEADLINE_EXCEEDED",
    "unavailable": "UNAVAILABLE",
}


class Status:
    def __init__(self, name: str) -> None:
        self.name = name


class RpcError(Exception):
    def __init__(self, status: str) -> None:
        super().__init__(status)
        self.status = status

    def code(self) -> Status:
        return Status(self.status)

    def details(self) -> str:
        return "refused by the test"


class Usage:
    prompt_tokens = 12
    completion_tokens = 5
    reasoning_tokens = 3


class Response:
    def __init__(self, content: str, finish: str = "REASON_STOP") -> None:
        self.content = content
        self.finish_reason = finish
        self.usage = Usage()


class Chat:
    def __init__(self, client: Client) -> None:
        self.client = client

    def sample(self) -> Response:
        answer = self.client.answers.pop(0)

        if isinstance(answer, Exception):
            raise answer

        return answer if isinstance(answer, Response) else Response(answer)


class Chats:
    def __init__(self, client: Client) -> None:
        self.client = client

    def create(self, **kwargs: Any) -> Chat:
        self.client.calls.append(kwargs)

        return Chat(self.client)


class Client:
    def __init__(self, answers: list[Any]) -> None:
        self.answers = list(answers)
        self.calls: list[dict[str, Any]] = []
        self.chat = Chats(self)


@pytest.fixture(autouse=True)
def xai_sdk(monkeypatch: pytest.MonkeyPatch) -> None:
    package = types.ModuleType("xai_sdk")
    chat = types.ModuleType("xai_sdk.chat")
    vars(chat).update(
        system=lambda text: ("system", text), user=lambda text: ("user", text)
    )
    vars(package).update(chat=chat)
    monkeypatch.setitem(sys.modules, "xai_sdk", package)
    monkeypatch.setitem(sys.modules, "xai_sdk.chat", chat)


def grok(answers: list[Any], model: str = "") -> tuple[GrokProvider, Client]:
    client = Client(answers)

    return GrokProvider(model=model, client=client, sleep=lambda _: None), client


class TestGrokContract(AIProviderContract):
    def make(self, answers: list[str]) -> GrokProvider:
        return grok(answers)[0]

    def failing(self, reason: Reason) -> GrokProvider:
        return grok([RpcError(CODES[reason]) for _ in range(5)])[0]


class TestFakeContract(AIProviderContract):
    def make(self, answers: list[str]) -> FakeProvider:
        return FakeProvider(answers=list(answers))

    def failing(self, reason: Reason) -> FakeProvider:
        return FakeProvider(answers=[AIProviderError("down", reason)])


def test_grok_sends_the_schema_the_effort_and_every_input_in_order():
    provider, client = grok(['{"summary": "s", "items": []}'])
    result = provider.generate(REQUEST, Answer)
    call = client.calls[0]

    assert call["model"] == "grok-4.7"
    assert call["response_format"] is Answer
    assert call["reasoning_effort"] == "medium"
    assert call["max_tokens"] == 500
    assert call["messages"][0] == ("system", "Summarize the inputs.")
    assert 'ref="a"' in call["messages"][1][1]
    assert (result.usage.input_tokens, result.usage.output_tokens) == (12, 8)


def test_grok_leaves_the_effort_out_for_a_model_without_it():
    provider, client = grok(['{"summary": "s", "items": []}'], model="grok-3")
    provider.generate(REQUEST, Answer)

    assert "reasoning_effort" not in client.calls[0]


def test_grok_retries_a_rate_limit_then_answers():
    provider, client = grok(
        [RpcError("RESOURCE_EXHAUSTED"), '{"summary": "s", "items": []}']
    )

    assert provider.generate(REQUEST, Answer).value.summary == "s"
    assert len(client.calls) == 2


def test_grok_never_retries_a_bad_key():
    provider, client = grok(
        [RpcError("UNAUTHENTICATED"), '{"summary": "s", "items": []}']
    )

    with pytest.raises(AIProviderError) as raised:
        provider.generate(REQUEST, Answer)

    assert raised.value.reason == "auth"
    assert len(client.calls) == 1


def test_grok_a_cut_answer_is_too_large():
    provider, _ = grok([Response('{"summary": "s"', "REASON_MAX_LEN")])

    with pytest.raises(AIProviderError) as raised:
        provider.generate(REQUEST, Answer)

    assert raised.value.reason == "too_large"


def test_grok_with_no_key_and_no_client_is_an_auth_error():
    with pytest.raises(AIProviderError) as raised:
        GrokProvider().generate(REQUEST, Answer)

    assert raised.value.reason == "auth"
