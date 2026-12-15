"""Tool hints, so a client can ask the human before anything irreversible, and the decorator every tool registers through."""

from __future__ import annotations

import functools
from collections.abc import Callable
from typing import Any

from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import Operation
from action_platform.mcp import guidance

try:
    from mcp.server.mcpserver.exceptions import ToolError
    from mcp.types import ToolAnnotations
except ImportError:

    class ToolAnnotations:
        """Stands in when the mcp extra is absent — a plugin module can still import its hints; only serving needs the SDK."""

        def __init__(self, **hints: Any) -> None:
            self.__dict__.update(hints)

    ToolError = ActionPlatformError

READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

WRITES_LOCAL = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

REACHES_OUT = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=False,
    idempotent_hint=False,
    open_world_hint=True,
)

DESTRUCTIVE = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=True,
    idempotent_hint=False,
    open_world_hint=True,
)


def _guard(fn: Callable) -> Callable:
    @functools.wraps(fn)
    def guarded(*args: Any, **kwargs: Any) -> Any:
        try:
            return fn(*args, **kwargs)
        except ActionPlatformError as e:
            message = guidance.refusal(e, fn.__doc__) if guidance.refused(e) else str(e)

            raise ToolError(message) from e

    return guarded


def tool(
    mcp: Any,
    operation: Operation | None = None,
    aliases: tuple[str, ...] | None = None,
    **options: Any,
) -> Callable:
    """`@tool(mcp, annotations=...)`: registers the function as an MCP tool whose platform errors — a refused permission, an unknown app, a git-flow violation — reach the model as the tool's error text instead of a bare `Error executing tool`. With an `operation` the tool takes its `<resource>_<verb>` name and its old names stay registered, marked deprecated; `aliases` names the only old ones this function answers to."""

    def decorate(fn: Callable) -> Callable:
        guarded = _guard(fn)

        if operation is None:
            return mcp.tool(**options)(guarded)

        registered = mcp.tool(name=operation.tool, **options)(guarded)

        for old in operation.legacy_mcp if aliases is None else aliases:
            mcp.tool(
                name=old,
                description=deprecated(old, operation.tool, fn.__doc__),
                **options,
            )(guarded)

        return registered

    return decorate


def legacy_tool(mcp: Any, old: str, new: str, **options: Any) -> Callable:
    """`@legacy_tool(mcp, "ci_run", "pipelines_get", annotations=...)`: registers a function that keeps an old tool's own parameters, labelled deprecated, with the same error handling as `tool`."""

    def decorate(fn: Callable) -> Callable:
        return mcp.tool(
            name=old, description=deprecated(old, new, fn.__doc__), **options
        )(_guard(fn))

    return decorate


def deprecated(old: str, new: str, doc: str | None) -> str:
    return f"Deprecated: `{old}` is now `{new}`. {doc or ''}".strip()
