"""The organization's event stream: followed as it arrives, or read in one bounded poll."""

from __future__ import annotations

import time
from collections.abc import Iterable, Iterator

from action_platform.remote.resources.base import Resource, _flag
from action_platform.remote.schemas import PlatformEvent, PlatformEvents

STREAM = "events/stream"
QUIET_SECONDS = 60.0
POLL_LIMIT = 200
POLL_WAIT_MAX = 10.0


def frames(lines: Iterable[str]) -> Iterator[str]:
    """The `data` of each Server-Sent Event; comments, `retry` and keep-alives are skipped."""
    data: list[str] = []

    for line in lines:
        if not line:
            if data:
                yield "\n".join(data)

            data = []

            continue

        if line.startswith("data:"):
            data.append(line[5:].removeprefix(" "))

    if data:
        yield "\n".join(data)


def matches(event: PlatformEvent, kind: str | None) -> bool:
    """`kind` names the event's kind or the subject it starts with, such as `session`."""
    if not kind:
        return True

    return event.kind == kind or event.kind.startswith(f"{kind}.")


class EventsAPI(Resource):
    def events(
        self,
        after: int | None = None,
        follow: bool = True,
        timeout: float = QUIET_SECONDS,
        organization: str | None = None,
    ) -> Iterator[PlatformEvent]:
        """The events after `after` (from the newest one without it) as they arrive; the stream ends when the platform closes it or it stays quiet for `timeout` seconds."""
        lines = self._stream(
            STREAM, organization, timeout, after=after, follow=_flag(follow)
        )

        for data in frames(lines):
            yield PlatformEvent.model_validate_json(data)

    def poll_events(
        self,
        after: int | None = None,
        wait: float = 0.0,
        kind: str | None = None,
        organization: str | None = None,
    ) -> PlatformEvents:
        """The events after `after`, waiting at most `wait` seconds (capped at ten) for new ones; `last_id` is the cursor of the next poll."""
        wait = min(max(wait, 0.0), POLL_WAIT_MAX)
        deadline = time.monotonic() + wait
        items: list[PlatformEvent] = []
        last_id = after

        for event in self.events(
            after, follow=wait > 0, timeout=max(wait, 1.0), organization=organization
        ):
            last_id = event.id

            if matches(event, kind):
                items.append(event)

            if len(items) >= POLL_LIMIT or (wait and time.monotonic() >= deadline):
                break

        return PlatformEvents(items=items, last_id=last_id)
