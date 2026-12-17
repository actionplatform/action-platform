"""Reads against a service's API run side by side, a few at a time."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from typing import TypeVar

WORKERS = 8

T = TypeVar("T")
R = TypeVar("R")


def each(read: Callable[[T], R], items: Iterable[T]) -> list[R]:
    """`read` applied to every item, at most `WORKERS` at a time, in the order of `items`."""
    items = list(items)

    if len(items) < 2:
        return [read(i) for i in items]

    with ThreadPoolExecutor(max_workers=min(WORKERS, len(items))) as pool:
        return list(pool.map(read, items))
