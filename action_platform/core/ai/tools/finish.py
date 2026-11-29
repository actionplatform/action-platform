"""The call that ends an agent's work: what it changed and why, in the words that go into the pull request."""

from __future__ import annotations

from action_platform.core.ai.tools.base import Refused, Tool, ToolResult, schema

FINISH = "finish"


class Finish(Tool):
    name = FINISH
    description = "End the work. `summary` says what was changed and why, or why it could not be fixed; the platform then runs the tests itself."
    parameters = schema(["summary"], summary={"type": "string"})

    def __call__(self, summary: str) -> ToolResult:
        if not summary.strip():
            raise Refused("the summary is empty")

        return ToolResult(True, summary.strip(), "done")


__all__ = ["FINISH", "Finish"]
