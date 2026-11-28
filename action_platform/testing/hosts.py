"""A code host's REST API in memory for the protection providers' tests: answers by (method, path), records every call."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

from action_platform.providers.protection.http import HostRefused

Answer = Any | HostRefused | Callable[[dict | None], Any]


class FakeHost:
    def __init__(self, routes: dict[tuple[str, str], Answer] | None = None) -> None:
        self.routes: dict[tuple[str, str], Answer] = dict(routes or {})
        self.calls: list[tuple[str, str, dict | None]] = []

    def __call__(self, method: str, path: str, body: dict | None = None) -> Any:
        self.calls.append((method, path, copy.deepcopy(body)))
        answer = self.routes.get(
            (method, path),
            HostRefused(f"{method} {path} → 404: Not Found", 404, "Not Found"),
        )

        if isinstance(answer, HostRefused):
            raise answer

        if callable(answer):
            return answer(body)

        return copy.deepcopy(answer)

    def sent(self, method: str) -> list[tuple[str, dict | None]]:
        return [(p, b) for m, p, b in self.calls if m == method]


def refused(status: int, detail: str = "refused") -> HostRefused:
    return HostRefused(f"→ {status}: {detail}", status, detail)
