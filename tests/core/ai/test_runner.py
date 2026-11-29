"""The runner on a FakeProvider: what is sent, the budget, the check, the one retry, the audit."""

from __future__ import annotations

import logging

import pytest
from pydantic import BaseModel

from action_platform.abc.ai import AIInput, AIProviderError, AIUsage
from action_platform.core.ai import (
    AIRunner,
    AITask,
    Dropped,
    SecretMasker,
    Validated,
    digest_of,
    ground,
    refs_of,
)
from action_platform.providers.ai import FakeProvider


class Note(BaseModel):
    text: str
    evidence: list[str]


class Notes(BaseModel):
    notes: list[Note]


class NotesTask(AITask[dict[str, str], Notes]):
    name = "notes"
    schema = Notes

    def system_prompt(self) -> str:
        return "Write one note per change."

    def collect(self, source: dict[str, str]) -> list[AIInput]:
        return [
            AIInput(ref=k, name=k, kind="file", content=v) for k, v in source.items()
        ]

    def validate(self, out: Notes, source: dict[str, str]) -> Validated[Notes]:
        grounded = ground(
            out.notes,
            set(source),
            lambda n: n.evidence,
            lambda n, refs: n.model_copy(update={"evidence": refs}),
            "notes",
        )

        return Validated(Notes(notes=grounded.kept), grounded.dropped)


SOURCE = {"a.py": "print('a')", "b.py": "print('b')"}


def good() -> dict:
    return {"notes": [{"text": "a changed", "evidence": ["a.py"]}]}


def test_an_answer_that_passes_the_check_is_returned_once():
    provider = FakeProvider(answers=[good()])
    outcome = AIRunner().run(NotesTask(), SOURCE, provider)

    assert outcome.value.notes[0].text == "a changed"
    assert outcome.dropped == []
    assert outcome.attempts == 1
    assert outcome.evidence == ["a.py", "b.py"]
    assert outcome.prompt_version == "v1"
    assert (outcome.provider, outcome.model) == ("fake", "fake-1")
    assert provider.requests[0].system == "Write one note per change."


def test_refused_parts_are_fed_back_once_and_the_better_answer_kept():
    ungrounded = {"notes": [{"text": "invented", "evidence": ["c.py"]}]}
    provider = FakeProvider(answers=[ungrounded, good()])
    outcome = AIRunner().run(NotesTask(), SOURCE, provider)

    assert outcome.attempts == 2
    assert outcome.dropped == []
    assert (
        "notes[0]: cites nothing that was sent: c.py" in provider.requests[1].feedback
    )
    assert outcome.usage == AIUsage(200, 100)


def test_after_the_retry_what_is_still_refused_is_dropped_with_its_reason():
    ungrounded = {
        "notes": [
            {"text": "x", "evidence": []},
            {"text": "a", "evidence": ["a.py", "z"]},
        ]
    }
    provider = FakeProvider(answers=[ungrounded, ungrounded])
    outcome = AIRunner().run(NotesTask(), SOURCE, provider)

    assert [n.evidence for n in outcome.value.notes] == [["a.py"]]
    assert outcome.dropped == [Dropped("notes[0]", "cites no input")]


def test_an_answer_off_the_schema_is_asked_again():
    provider = FakeProvider(answers=[{"notes": "nope"}, good()])
    outcome = AIRunner().run(NotesTask(), SOURCE, provider)

    assert outcome.attempts == 2
    assert "did not match the schema" in provider.requests[1].feedback


def test_a_provider_failure_is_raised_and_audited(caplog):
    provider = FakeProvider(answers=[AIProviderError("no", "auth")])

    with (
        caplog.at_level(logging.INFO, logger="action_platform.ai"),
        pytest.raises(AIProviderError),
    ):
        AIRunner().run(NotesTask(), SOURCE, provider)

    assert "ai notes: auth via fake/fake-1" in caplog.text


def test_the_audit_line_names_no_content_and_no_key(caplog):
    provider = FakeProvider(api_key="xai-secret-key", answers=[good()])

    with caplog.at_level(logging.INFO, logger="action_platform.ai"):
        AIRunner().run(NotesTask(), {"a.py": "very private body"}, provider)

    assert "ai notes: ok via fake/fake-1" in caplog.text
    assert "private" not in caplog.text
    assert "xai-secret-key" not in caplog.text


def test_secret_files_are_never_sent_and_the_model_is_told():
    source = {
        ".env": "TOKEN=abc",
        "config/.env.production": "X=1",
        ".env.example": "X=",
        "a.py": "x",
    }
    prepared = AIRunner().prepare(NotesTask(), source)
    sent = [i.name for i in prepared.inputs]

    assert ".env" not in sent and "config/.env.production" not in sent
    assert ".env.example" in sent and "a.py" in sent
    assert prepared.skipped == [".env", "config/.env.production"]
    assert prepared.inputs[-1].kind == "notice"
    assert ".env was not sent" in prepared.inputs[-1].content


def test_inputs_past_the_budget_are_trimmed_then_left_out_with_a_notice():
    source = {"a": "x" * 600, "b": "y" * 900, "c": "z" * 10}
    prepared = AIRunner(budget=1200).prepare(NotesTask(), source)
    by_name = {i.name: i.content for i in prepared.inputs}

    assert by_name["a"] == "x" * 600
    assert by_name["b"].startswith("y" * 600) and by_name["b"].endswith("[trimmed]")
    assert "c" not in by_name
    assert prepared.notices == [
        "b was trimmed to 600 of 900 characters",
        "c was left out: the input budget is spent",
    ]


def test_the_digest_follows_the_inputs_and_the_prompt_version():
    task = NotesTask()
    inputs = [AIInput("a", "a", "file", "1")]
    other = type("NotesV2", (NotesTask,), {"prompt_version": "v2"})()

    assert digest_of(task, inputs) == digest_of(task, list(inputs))
    assert digest_of(task, inputs) != digest_of(task, [AIInput("a", "a", "file", "2")])
    assert digest_of(task, inputs) != digest_of(other, inputs)


def test_the_masker_redacts_tokens_and_assigned_secrets():
    masker = SecretMasker()
    text = masker.redact(
        "token: ghp_"
        + "a" * 36
        + "\nAPI_KEY=supersecretvalue\nname: ${{ secrets.API_KEY }}\n"
    )

    assert "ghp_" not in text
    assert "supersecretvalue" not in text
    assert "${{ secrets.API_KEY }}" in text


def test_refs_of_lists_every_input():
    assert refs_of(
        [AIInput("a", "a", "file", ""), AIInput("b", "b", "commit", "")]
    ) == {"a", "b"}
