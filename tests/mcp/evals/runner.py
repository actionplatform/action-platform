"""Scores which tools a model picks for the golden tasks; a model is asked only when the runner is started by hand."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable, Iterable
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from action_platform.remote.client import Remote

TASKS = Path(__file__).resolve().parents[1] / "golden_tasks.json"

Chooser = Callable[[str, list[dict[str, Any]]], list[str]]


@dataclass(frozen=True)
class Task:
    task: str
    tools: tuple[str, ...]
    domain: str


@dataclass(frozen=True)
class Result:
    task: Task
    chosen: tuple[str, ...]
    passed: bool
    recall: float


@dataclass(frozen=True)
class Report:
    results: list[Result]
    skipped: list[Task] = field(default_factory=list)

    @property
    def accuracy(self) -> float:
        return (
            sum(r.passed for r in self.results) / len(self.results)
            if self.results
            else 0.0
        )

    @property
    def failing(self) -> list[Result]:
        return [r for r in self.results if not r.passed]

    def by_domain(self) -> dict[str, tuple[int, int]]:
        found: dict[str, tuple[int, int]] = {}

        for r in self.results:
            passed, total = found.get(r.task.domain, (0, 0))
            found[r.task.domain] = (passed + r.passed, total + 1)

        return dict(sorted(found.items()))

    def render(self) -> str:
        lines = [
            f"accuracy {self.accuracy:.0%} ({sum(r.passed for r in self.results)}/{len(self.results)} tasks)"
        ]

        for domain, (passed, total) in self.by_domain().items():
            lines.append(f"  {domain}: {passed}/{total}")

        if self.skipped:
            lines.append(
                f"skipped, no expected tool on this server: {', '.join(t.task for t in self.skipped)}"
            )

        for r in self.failing:
            lines.append(
                f"FAIL {r.task.task!r} ({r.task.domain}): chose {', '.join(r.chosen) or 'nothing'}, expected one of {', '.join(r.task.tools)}"
            )

        return "\n".join(lines)


def load(path: Path = TASKS) -> list[Task]:
    """The golden tasks: what a user asks, the tools that answer it, and the catalog domain it belongs to."""
    return [
        Task(row["task"], tuple(row["tools"]), row["domain"])
        for row in json.loads(path.read_text(encoding="utf-8"))
    ]


@contextmanager
def offline():
    """The hosted server built without a login, for its tool definitions only."""
    original = Remote.from_credentials
    Remote.from_credentials = classmethod(lambda cls, s=None: Remote.__new__(cls))

    try:
        yield
    finally:
        Remote.from_credentials = original


def definitions(remote: bool = True) -> list[dict[str, Any]]:
    """The current tools of a server as a model sees them: name, description, input schema."""
    from action_platform.mcp import catalog, server

    with offline():
        listed = asyncio.run(server.build("" if remote else None).list_tools())

    return [
        {
            "name": t.name,
            "description": t.description,
            "input_schema": t.input_schema,
        }
        for t in listed
        if not catalog.deprecated(t.description)
    ]


def score(task: Task, chosen: Iterable[str]) -> Result:
    """Passes when the first tool chosen is one the task expects; `recall` is the share of the expected tools chosen at all."""
    picks = tuple(chosen)
    expected = set(task.tools)

    return Result(
        task=task,
        chosen=picks,
        passed=bool(picks) and picks[0] in expected,
        recall=len(expected & set(picks)) / len(expected),
    )


def run(
    choose: Chooser, tools: list[dict[str, Any]], tasks: list[Task] | None = None
) -> Report:
    """Asks `choose` for the tools of every task whose expected tools this server serves."""
    served = {t["name"] for t in tools}
    results: list[Result] = []
    skipped: list[Task] = []

    for task in tasks if tasks is not None else load():
        if not served & set(task.tools):
            skipped.append(task)
            continue

        results.append(score(task, choose(task.task, tools)))

    return Report(results, skipped)
