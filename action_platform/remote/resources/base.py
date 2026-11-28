"""What every resource of the client shares: the timeouts, the path and answer helpers, and `Resource`, whose `_call` the composed `Remote` provides."""

from __future__ import annotations

import urllib.parse
from functools import cache
from typing import Any

from pydantic import TypeAdapter

JOB_FINISHED = ("done", "failed")
JOB_POLL_SECONDS = 3.0
JOB_WAIT_SECONDS = 900.0
REQUEST_SECONDS = 60.0
INIT_SECONDS = 600.0


def _segment(value: str) -> str:
    return urllib.parse.quote(value, safe="")


def _flag(value: bool) -> str:
    return "true" if value else "false"


@cache
def _adapter(kind: Any) -> TypeAdapter:
    return TypeAdapter(kind)


def _as(kind: Any, payload: Any) -> Any:
    """The API's answer as the schema that describes it; a model names what is guaranteed and keeps the rest."""
    return _adapter(kind).validate_python(payload)


class Resource:
    """One resource of the hosted platform's API; every call goes through `_call`."""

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
