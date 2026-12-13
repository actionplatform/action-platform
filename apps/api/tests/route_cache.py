"""Builds each FastAPI route's dependency tree and response field once per test process instead of once per test app."""

from __future__ import annotations

import functools
import sys
from collections.abc import Callable
from importlib import import_module
from typing import Any

SHARED = (
    ("fastapi.dependencies.utils", "get_dependant"),
    ("fastapi.utils", "create_model_field"),
)


MEMOIZED: set[Callable[..., Any]] = set()


def frozen(value: Any) -> Any:
    if isinstance(value, list | tuple):
        return tuple(frozen(item) for item in value)

    if isinstance(value, set | frozenset):
        return frozenset(frozen(item) for item in value)

    if isinstance(value, dict):
        return tuple(sorted((key, frozen(item)) for key, item in value.items()))

    return value


def memoized(function: Callable[..., Any]) -> Callable[..., Any]:
    store: dict[Any, Any] = {}

    @functools.wraps(function)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            key = (frozen(args), frozen(kwargs))
            hash(key)
        except TypeError:
            return function(*args, **kwargs)

        if key not in store:
            store[key] = function(*args, **kwargs)

        return store[key]

    MEMOIZED.add(wrapper)

    return wrapper


def share_route_building() -> None:
    for module_name, attribute in SHARED:
        original = getattr(import_module(module_name), attribute)

        if original in MEMOIZED:
            continue

        shared = memoized(original)

        for name, module in list(sys.modules.items()):
            if (
                name.startswith("fastapi")
                and getattr(module, attribute, None) is original
            ):
                setattr(module, attribute, shared)
