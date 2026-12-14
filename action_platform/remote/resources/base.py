"""What every resource of the client shares: the timeouts, the path and answer helpers, and `Resource`, whose `_call` and `_stream` the composed `Remote` provides."""

from __future__ import annotations

import urllib.parse
from collections.abc import Iterator
from functools import cache
from typing import Any

from pydantic import TypeAdapter

from action_platform.remote.schemas.approvals import ApprovalHeld

JOB_FINISHED = ("done", "failed")
JOB_POLL_SECONDS = 3.0
JOB_WAIT_SECONDS = 900.0
REQUEST_SECONDS = 60.0
INIT_SECONDS = 600.0


def _segment(value: str) -> str:
    return urllib.parse.quote(value, safe="")


def _flag(value: bool) -> str:
    return "true" if value else "false"


def in_session(body: dict[str, Any], session_id: str | None) -> dict[str, Any]:
    """The body with the agent session it belongs to, when there is one."""
    return {**body, "session_id": session_id} if session_id else body


@cache
def _adapter(kind: Any) -> TypeAdapter:
    return TypeAdapter(kind)


def _as(kind: Any, payload: Any) -> Any:
    """The API's answer as the schema that describes it; a model names what is guaranteed and keeps the rest."""
    return _adapter(kind).validate_python(payload)


def _held(payload: Any) -> Any:
    """The answer of a call the approval policy held, as `ApprovalHeld`; None for any other answer."""
    if isinstance(payload, dict) and payload.get("approval") and payload.get("message"):
        return ApprovalHeld.model_validate(payload)

    return None


def _or_held(kind: Any, payload: Any) -> Any:
    """The answer as `kind`, or as `ApprovalHeld` when the approval policy held the call."""
    return _held(payload) or _as(kind, payload)


class Resource:
    """One resource of the hosted platform's API; every call goes through `_call`, every event stream through `_stream`."""

    server: str
    token: str
    client: str

    def _call(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        organization: str | None = None,
        timeout: float = REQUEST_SECONDS,
        **query: Any,
    ) -> Any:
        raise NotImplementedError

    def _stream(
        self,
        path: str,
        organization: str | None = None,
        timeout: float = REQUEST_SECONDS,
        **query: Any,
    ) -> Iterator[str]:
        raise NotImplementedError
