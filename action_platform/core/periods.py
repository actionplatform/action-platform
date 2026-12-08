"""The windows a delivery metric can be read over: `--since 7d|30d|90d`, the days the platform answers for."""

from __future__ import annotations

from action_platform.core.exception import ActionPlatformError

WINDOWS: dict[str, int] = {"7d": 7, "30d": 30, "90d": 90}


def days(since: str) -> int:
    """The number of days `since` stands for; anything but the allowed windows is refused with the list."""
    if since not in WINDOWS:
        raise ActionPlatformError(
            f"since {since!r} is not one of: {', '.join(WINDOWS)}"
        )

    return WINDOWS[since]
