"""Asks an Anthropic model which tool it would call for a task."""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

URL = "https://api.anthropic.com/v1/messages"

VERSION = "2023-06-01"

SYSTEM = "You operate the Action Platform through its tools. Call the tool that does what the user asks."


class Missing(Exception):
    """No model or no key was given, so nothing can be asked."""


def chooser(model: str | None = None, key: str | None = None):
    """A `Chooser` that sends the task and the tools to the Messages API and answers the names of the tools the model called, in order."""
    model = model or os.environ.get("AP_EVAL_MODEL")
    key = key or os.environ.get("ANTHROPIC_API_KEY")

    if not model:
        raise Missing("name the model with --model or AP_EVAL_MODEL")

    if not key:
        raise Missing("set ANTHROPIC_API_KEY")

    def choose(task: str, tools: list[dict[str, Any]]) -> list[str]:
        body = json.dumps(
            {
                "model": model,
                "max_tokens": 1024,
                "system": SYSTEM,
                "tools": tools,
                "tool_choice": {"type": "any"},
                "messages": [{"role": "user", "content": task}],
            }
        ).encode()
        request = urllib.request.Request(
            URL,
            data=body,
            method="POST",
            headers={
                "x-api-key": key,
                "anthropic-version": VERSION,
                "content-type": "application/json",
            },
        )

        with urllib.request.urlopen(request, timeout=120) as response:
            answer = json.load(response)

        return [
            b["name"] for b in answer.get("content", []) if b.get("type") == "tool_use"
        ]

    return choose
