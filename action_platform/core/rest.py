"""Tiny JSON-over-HTTPS helper shared by the REST providers and the core. Standard library only."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from action_platform.core import destination
from action_platform.core.exception import ProviderError


class Missing(ProviderError):
    """The host answered 404."""


def call(
    method: str,
    url: str,
    headers: dict[str, str],
    body: Optional[dict] = None,
    ok: tuple[int, ...] = (200, 201, 204),
) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "accept": "application/json",
            "user-agent": "action-platform",
            **({"content-type": "application/json"} if data is not None else {}),
            **headers,
        },
    )

    try:
        with destination.urlopen(req, timeout=60) as res:
            raw = res.read()

            if res.status not in ok:
                raise ProviderError(f"{method} {url} → {res.status}")

            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace")
        try:
            payload = json.loads(raw)
            detail = payload.get("message") or payload.get("error") or str(payload)
            errors = payload.get("errors")
            if isinstance(errors, list):
                extra = [
                    x.get("message") if isinstance(x, dict) else str(x) for x in errors
                ]
                detail = f"{detail} ({'; '.join(m for m in extra if m)})"
        except ValueError:
            detail = raw or e.reason

        error = Missing if e.code == 404 else ProviderError

        raise error(f"{method} {url} → {e.code}: {detail}") from e
    except urllib.error.URLError as e:
        raise ProviderError(f"cannot reach {url}: {e.reason}") from e


def text(url: str, headers: dict[str, str]) -> Optional[str]:
    """The body of a GET as text, for endpoints that answer a file as it is; None on 404."""
    req = urllib.request.Request(
        url, method="GET", headers={"user-agent": "action-platform", **headers}
    )

    try:
        with destination.urlopen(req, timeout=60) as res:
            return res.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None

        raise ProviderError(
            f"GET {url} → {e.code}: {e.read().decode(errors='replace')[:300] or e.reason}"
        ) from e
    except urllib.error.URLError as e:
        raise ProviderError(f"cannot reach {url}: {e.reason}") from e


def location(
    method: str,
    url: str,
    headers: dict[str, str],
    ok: tuple[int, ...] = (200, 201, 202),
) -> Optional[str]:
    """`call` for an endpoint that answers where its result will be: the `Location` header, or None."""
    req = urllib.request.Request(
        url,
        data=b"" if method != "GET" else None,
        method=method,
        headers={
            "accept": "application/json",
            "user-agent": "action-platform",
            **headers,
        },
    )

    try:
        with destination.urlopen(req, timeout=60) as res:
            if res.status not in ok:
                raise ProviderError(f"{method} {url} → {res.status}")

            return res.headers.get("Location")
    except urllib.error.HTTPError as e:
        raise ProviderError(
            f"{method} {url} → {e.code}: {e.read().decode(errors='replace')[:300] or e.reason}"
        ) from e
    except urllib.error.URLError as e:
        raise ProviderError(f"cannot reach {url}: {e.reason}") from e


def get_pages(
    url: str,
    headers: dict[str, str],
    limit: int = 20,
    enough: Optional[Callable[[list[Any]], bool]] = None,
) -> list[Any]:
    """Every row of a `per_page`/`page` paginated listing (GitHub, GitLab), up to `limit` pages, or until `enough` says a page was the last one needed."""
    out: list[Any] = []
    separator = "&" if "?" in url else "?"

    for page in range(1, limit + 1):
        rows = call("GET", f"{url}{separator}per_page=100&page={page}", headers)

        if not isinstance(rows, list):
            break

        out.extend(rows)

        if len(rows) < 100 or (enough is not None and enough(rows)):
            break

    return out


def get_values(
    url: str,
    headers: dict[str, str],
    enough: Optional[Callable[[list[Any]], bool]] = None,
) -> list[Any]:
    """Every row of a `values`/`next` paginated listing (Bitbucket), or until `enough` says a page was the last one needed; a `next` off the listing's origin is refused."""
    out: list[Any] = []
    next_url: Optional[str] = url

    while next_url:
        data = call("GET", destination.same_origin(next_url, url), headers) or {}
        rows = data.get("values", [])
        out.extend(rows)
        next_url = None if enough is not None and enough(rows) else data.get("next")

    return out


def parse_utc(value: Optional[str]) -> Optional[datetime]:
    """An ISO timestamp from a provider, as naive UTC."""
    if not value:
        return None

    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))

    return (
        parsed.astimezone(timezone.utc).replace(tzinfo=None)
        if parsed.tzinfo
        else parsed
    )


def older_than(
    since: Optional[datetime], field: str
) -> Optional[Callable[[list[Any]], bool]]:
    """For a listing sorted by `field` newest first: a page whose last row is older than `since` is the last one needed."""
    if since is None:
        return None

    def enough(rows: list[Any]) -> bool:
        last = parse_utc((rows[-1] or {}).get(field)) if rows else None

        return last is not None and last < since

    return enough
