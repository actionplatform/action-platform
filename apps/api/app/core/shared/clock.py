"""Naive UTC timestamps, the way the database stores them."""

from datetime import datetime, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def parse_utc(value: str | None) -> datetime | None:
    """An ISO timestamp from a provider, as naive UTC."""
    if not value:
        return None

    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))

    return (
        parsed.astimezone(timezone.utc).replace(tzinfo=None)
        if parsed.tzinfo
        else parsed
    )


def zone_of(name: str | None) -> tzinfo:
    """The IANA zone a viewer named; UTC when absent or unknown."""
    name = (name or "").strip()

    if not name or len(name) > 64:
        return timezone.utc

    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return timezone.utc


def day_start(moment: datetime, zone: tzinfo) -> datetime:
    """Midnight of the day `moment` (naive UTC) falls on in `zone`, as naive UTC."""
    local = moment.replace(tzinfo=timezone.utc).astimezone(zone)
    start = local.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)

    return start.replace(tzinfo=zone).astimezone(timezone.utc).replace(tzinfo=None)
