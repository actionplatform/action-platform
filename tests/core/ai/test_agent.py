"""The agent loop on scripted sessions: it finishes, it stops at each budget, it stops when cancelled, a refused tool reaches the model as a refusal, and nothing secret reaches the model."""

from __future__ import annotations

from pathlib import Path

import pytest

from action_platform.abc.ai import AIProviderError, AIUsage
from action_platform.core.ai.agent import AIAgent, Budget, clip, fix_prompt
from action_platform.core.ai.tools import FINISH, fix_toolset
from action_platform.providers.ai import FakeProvider
from tests.core.ai.sandbox import ScriptedSandbox, repo

TOKEN = "ghp_" + "a" * 36


@pytest.fixture
def sandbox(tmp_path: Path) -> ScriptedSandbox:
    root = repo(
        tmp_path / "repo",
        {
            "platform.toml": '[project]\nlanguage = "python"\n',
            "app/main.py": "def add(a, b):\n    return a - b\n",
            "app/settings.py": f"GITHUB_TOKEN = '{TOKEN}'\n",
        },
    )

    return ScriptedSandbox(root)


def agent(fake: FakeProvider, sandbox: ScriptedSandbox, **kwargs: object) -> AIAgent:
    return AIAgent(fake, fix_toolset(sandbox), **kwargs)


def test_a_session_that_fixes_the_code_and_finishes(sandbox: ScriptedSandbox):
    fake = FakeProvider()
    fake.steps = [
        fake.call("read_file", path="app/main.py"),
        fake.call("patch_file", path="app/main.py", old="a - b", new="a + b"),
        fake.call("run_command", verb="test"),
        fake.call("finish", summary="add() subtracted; it adds now."),
    ]
    events: list[str] = []

    outcome = agent(fake, sandbox, on_event=events.append).run("system", "Fix add().")

    assert outcome.status == "finished"
    assert outcome.summary == "add() subtracted; it adds now."
    assert outcome.steps == 4
    assert outcome.usage == AIUsage(400, 200)
    assert "a + b" in (sandbox.root / "app/main.py").read_text(encoding="utf-8")
    assert [e.role for e in outcome.transcript] == ["user"] + ["assistant", "tool"] * 4
    assert outcome.transcript[2].tool == "read_file"
    assert events[-1] == "finish: done"
    assert [m.role for m in fake.conversations[1]] == [
        "system",
        "user",
        "assistant",
        "tool",
    ]
    assert {t.name for t in fake.tools[0]} >= {"read_file", "run_command", "finish"}


def test_the_turn_budget_stops_the_session(sandbox: ScriptedSandbox):
    fake = FakeProvider()
    fake.steps = [fake.call("list_files") for _ in range(5)]

    outcome = agent(fake, sandbox, budget=Budget(steps=3)).run("s", "b")

    assert outcome.status == "budget"
    assert "3 turns" in outcome.reason
    assert outcome.steps == 3
    assert len(fake.steps) == 2


def test_the_token_budget_stops_the_session(sandbox: ScriptedSandbox):
    fake = FakeProvider(usage=AIUsage(600, 400))
    fake.steps = [fake.call("list_files") for _ in range(5)]

    outcome = agent(fake, sandbox, budget=Budget(tokens=2000)).run("s", "b")

    assert outcome.status == "budget"
    assert "2000 tokens" in outcome.reason
    assert outcome.steps == 2


def test_the_time_budget_stops_the_session(sandbox: ScriptedSandbox):
    fake = FakeProvider()
    fake.steps = [fake.call("list_files") for _ in range(5)]
    ticks = iter(range(0, 1000, 100))

    outcome = agent(
        fake, sandbox, budget=Budget(seconds=250), clock=lambda: float(next(ticks))
    ).run("s", "b")

    assert outcome.status == "budget"
    assert "250 seconds" in outcome.reason


def test_a_cancelled_session_stops_before_the_next_turn(sandbox: ScriptedSandbox):
    fake = FakeProvider()
    fake.steps = [fake.call("list_files") for _ in range(3)]
    asked = iter([False, True])

    outcome = agent(fake, sandbox, should_stop=lambda: next(asked)).run("s", "b")

    assert outcome.status == "cancelled"
    assert outcome.steps == 1


def test_a_provider_error_fails_the_session(sandbox: ScriptedSandbox):
    fake = FakeProvider(steps=[AIProviderError("bad key", "auth")])

    outcome = agent(fake, sandbox).run("s", "b")

    assert outcome.status == "failed"
    assert outcome.reason == "auth: bad key"


def test_a_tool_not_allowlisted_is_refused_and_the_session_goes_on(
    sandbox: ScriptedSandbox,
):
    fake = FakeProvider()
    fake.steps = [
        fake.call("shell", command="rm -rf /"),
        fake.call("finish", summary="gave up"),
    ]

    outcome = agent(fake, sandbox).run("s", "b")
    refusal = outcome.transcript[2]

    assert outcome.status == "finished"
    assert refusal.tool == "shell"
    assert not refusal.ok
    assert "not an allowed tool" in refusal.content
    assert fake.conversations[1][-1].content == refusal.content


def test_path_traversal_is_refused_inside_a_session(sandbox: ScriptedSandbox):
    fake = FakeProvider()
    fake.steps = [
        fake.call("write_file", path="../escape.py", content="x"),
        fake.call("finish", summary="s"),
    ]

    outcome = agent(fake, sandbox).run("s", "b")

    assert not outcome.transcript[2].ok
    assert "leaves the checkout" in outcome.transcript[2].content
    assert not (sandbox.root.parent / "escape.py").exists()


def test_secrets_are_masked_in_everything_the_model_reads(sandbox: ScriptedSandbox):
    fake = FakeProvider()
    fake.steps = [
        fake.call("read_file", path="app/settings.py"),
        fake.call("search", pattern="ghp_"),
        fake.call("finish", summary="done"),
    ]

    outcome = agent(fake, sandbox).run(f"system {TOKEN}", f"brief API_KEY={TOKEN}")
    sent = " ".join(m.content for c in fake.conversations for m in c)

    assert TOKEN not in sent
    assert TOKEN not in str([e.as_dict() for e in outcome.transcript])
    assert "****" in sent


def test_a_turn_without_tools_is_nudged_once_then_ends(sandbox: ScriptedSandbox):
    fake = FakeProvider()
    fake.steps = [fake.say("thinking"), fake.say("nothing to change")]

    outcome = agent(fake, sandbox).run("s", "b")

    assert outcome.status == "finished"
    assert outcome.summary == "nothing to change"
    assert "call `finish`" in fake.conversations[1][-1].content


def test_long_tool_output_is_clipped_in_the_middle():
    text = "a" * 30 + "b" * 30

    clipped = clip(text, 20)

    assert clipped.startswith("a" * 10)
    assert clipped.endswith("b" * 10)
    assert "40 characters cut" in clipped


def test_the_fix_prompt_names_only_tools_the_toolset_has(sandbox: ScriptedSandbox):
    prompt = fix_prompt()
    names = fix_toolset(sandbox).names()

    for tool in ("relock", "run_command", FINISH):
        assert f"`{tool}`" in prompt
        assert tool in names
