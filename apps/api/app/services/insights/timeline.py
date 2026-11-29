"""Rows grouped by app and ordered by a moment, so a window over some apps is read with two binary searches per app instead of a scan of every row."""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Callable, Iterable
from datetime import datetime
from typing import Generic, TypeVar

from app.services.insights.metrics import Window

R = TypeVar("R")


class Timeline(Generic[R]):
    def __init__(
        self,
        rows: Iterable[R],
        app_of: Callable[[R], str],
        moment: Callable[[R], datetime | None],
    ) -> None:
        lanes: dict[str, list[tuple[datetime, R]]] = {}

        for row in rows:
            at = moment(row)

            if at is not None:
                lanes.setdefault(app_of(row), []).append((at, row))

        self._moments: dict[str, list[datetime]] = {}
        self._rows: dict[str, list[R]] = {}

        for app_id, lane in lanes.items():
            lane.sort(key=lambda pair: pair[0])
            self._moments[app_id] = [at for at, _ in lane]
            self._rows[app_id] = [row for _, row in lane]

    def within(self, ids: Iterable[str], window: Window) -> list[R]:
        """The rows of the apps `ids` whose moment `window` holds."""
        out: list[R] = []

        for app_id in ids:
            moments = self._moments.get(app_id)

            if moments:
                start = bisect_left(moments, window.start)
                end = bisect_left(moments, window.end)
                out.extend(self._rows[app_id][start:end])

        return out
