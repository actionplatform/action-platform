"""Tiny JSON-over-HTTPS helper shared by the REST providers and the core. Standard library only."""

from __future__ import annotations

import json
import shutil
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.message import Message
from pathlib import Path
from typing import Any, Protocol

from action_platform.core import github_permissions
from action_platform.core.exception import ProviderError
from action_platform.core.security import destination


class Missing(ProviderError):
    """The host answered 404."""


class Unavailable(ProviderError):
    """The host answered 502, 503 or 504: it could not serve the request right now."""


class RateLimited(ProviderError):
    """The host refused because the quota of the credential is spent, until `reset_at`."""

    def __init__(self, message: str, reset_at: datetime | None = None) -> None:
        super().__init__(message)
        self.reset_at = reset_at


class PermissionMissing(ProviderError):
    """GitHub refused with "Resource not accessible by integration": the App lacks `permission` at `level`."""

    def __init__(
        self, message: str, permission: str | None = None, level: str | None = None
    ) -> None:
        super().__init__(message)
        self.permission = permission
        self.level = level


@dataclass(frozen=True)
class Limit:
    remaining: int | None
    limit: int | None
    reset_at: datetime | None


@dataclass(frozen=True)
class Cached:
    etag: str | None
    last_modified: str | None
    body: Any


class ResponseCache(Protocol):
    def load(self, url: str) -> Cached | None: ...

    def store(self, url: str, cached: Cached) -> None: ...


class Meter(Protocol):
    def observe(self, limit: Limit) -> None: ...


@dataclass(frozen=True)
class Transport:
    cache: ResponseCache | None = None
    meter: Meter | None = None


DIRECT = Transport()

_transport: ContextVar[Transport] = ContextVar("rest_transport", default=DIRECT)


@contextmanager
def transport(
    cache: ResponseCache | None = None, meter: Meter | None = None
) -> Iterator[None]:
    """Within the block, GETs revalidate against `cache` (a 304 costs no quota on GitHub) and every answer's quota headers reach `meter`."""
    token = _transport.set(Transport(cache, meter))

    try:
        yield
    finally:
        _transport.reset(token)


def limit_of(headers: Mapping[str, str] | Message) -> Limit | None:
    """The quota a response reports: `X-RateLimit-*` (GitHub), `RateLimit-*` (GitLab), `Retry-After`."""

    def number(*names: str) -> int | None:
        for name in names:
            value = headers.get(name)

            if value is not None and value.strip().lstrip("-").isdigit():
                return int(value)

        return None

    remaining = number("x-ratelimit-remaining", "ratelimit-remaining")
    reset = number("x-ratelimit-reset", "ratelimit-reset")
    retry = number("retry-after")
    reset_at = None

    if reset is not None:
        reset_at = datetime.fromtimestamp(reset, timezone.utc).replace(tzinfo=None)
    elif retry is not None:
        reset_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(
            seconds=retry
        )

    if remaining is None and reset_at is None:
        return None

    if remaining is None and retry is not None:
        remaining = 0

    return Limit(remaining, number("x-ratelimit-limit", "ratelimit-limit"), reset_at)


UNAVAILABLE = (502, 503, 504)
BACKOFF = (1.0, 3.0)


def _spent(code: int, limit: Limit | None, detail: str) -> bool:
    if code not in (403, 429) or limit is None:
        return False

    return limit.remaining == 0 or "rate limit" in detail.lower()


def _opened(req: urllib.request.Request, attempts: int) -> Any:
    for _ in range(attempts - 1):
        try:
            return destination.urlopen(req, timeout=60)
        except ConnectionResetError:
            continue

    return destination.urlopen(req, timeout=60)


def call(
    method: str,
    url: str,
    headers: dict[str, str],
    body: dict | None = None,
    ok: tuple[int, ...] = (200, 201, 204),
) -> Any:
    """A JSON request; a GET the host could not serve (502, 503, 504) is asked again after a short wait, a write never is, since it may have been applied."""
    waits = iter(BACKOFF if method == "GET" else ())

    while True:
        try:
            return _send(method, url, headers, body, ok)
        except Unavailable:
            wait = next(waits, None)

            if wait is None:
                raise

            time.sleep(wait)


def _send(
    method: str,
    url: str,
    headers: dict[str, str],
    body: dict | None,
    ok: tuple[int, ...],
) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    current = _transport.get()
    cached = current.cache.load(url) if current.cache and method == "GET" else None
    revalidate = {}

    if cached is not None and cached.etag:
        revalidate["if-none-match"] = cached.etag
    elif cached is not None and cached.last_modified:
        revalidate["if-modified-since"] = cached.last_modified

    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "accept": "application/json",
            "user-agent": "action-platform",
            **({"content-type": "application/json"} if data is not None else {}),
            **revalidate,
            **headers,
        },
    )

    try:
        with _opened(req, 2 if method == "GET" else 1) as res:
            raw = res.read()
            _observe(current, res.headers)

            if res.status not in ok:
                raise ProviderError(f"{method} {url} → {res.status}")

            parsed = json.loads(raw) if raw else None
            etag, modified = res.headers.get("etag"), res.headers.get("last-modified")

            if current.cache and method == "GET" and (etag or modified):
                current.cache.store(url, Cached(etag, modified, parsed))

            return parsed
    except urllib.error.HTTPError as e:
        _observe(current, e.headers)

        if e.code == 304 and cached is not None:
            return cached.body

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

        limit = limit_of(e.headers)

        if _spent(e.code, limit, str(detail)):
            raise RateLimited(
                f"{method} {url} → {e.code}: {detail}",
                limit.reset_at if limit else None,
            ) from e

        if (
            e.code == 403
            and "resource not accessible by integration" in str(detail).lower()
        ):
            raise _not_permitted(method, url, str(detail)) from e

        error = (
            Missing
            if e.code == 404
            else Unavailable
            if e.code in UNAVAILABLE
            else ProviderError
        )

        raise error(f"{method} {url} → {e.code}: {detail}") from e
    except urllib.error.URLError as e:
        raise ProviderError(f"cannot reach {url}: {e.reason}") from e
    except ConnectionResetError as e:
        raise ProviderError(f"{method} {url} → connection closed: {e}") from e


def _not_permitted(method: str, url: str, detail: str) -> PermissionMissing:
    needed = github_permissions.required(method, url)
    head = f"{method} {url} → 403: {detail}."

    if needed is None:
        return PermissionMissing(
            f"{head} The GitHub App lacks a permission this request needs."
        )

    name, level = needed

    return PermissionMissing(
        f"{head} The GitHub App lacks the {github_permissions.label(name, level)} permission.",
        name,
        level,
    )


def _observe(current: Transport, headers: Mapping[str, str] | Message) -> None:
    if current.meter is None:
        return

    limit = limit_of(headers)

    if limit is not None:
        current.meter.observe(limit)


def text(url: str, headers: dict[str, str]) -> str | None:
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


def download(url: str, headers: dict[str, str], dest: Path) -> None:
    """The body of a GET streamed into the file `dest`, for archives; `Missing` on 404."""
    req = urllib.request.Request(
        url, method="GET", headers={"user-agent": "action-platform", **headers}
    )

    try:
        with destination.urlopen(req, timeout=300) as res, dest.open("wb") as out:
            _observe(_transport.get(), res.headers)
            shutil.copyfileobj(res, out, 1 << 20)
    except urllib.error.HTTPError as e:
        _observe(_transport.get(), e.headers)

        if e.code == 404:
            raise Missing(f"GET {url} → 404") from e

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
) -> str | None:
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
    enough: Callable[[list[Any]], bool] | None = None,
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
    enough: Callable[[list[Any]], bool] | None = None,
) -> list[Any]:
    """Every row of a `values`/`next` paginated listing (Bitbucket), or until `enough` says a page was the last one needed; a `next` off the listing's origin is refused."""
    out: list[Any] = []
    next_url: str | None = url

    while next_url:
        data = call("GET", destination.same_origin(next_url, url), headers) or {}
        rows = data.get("values", [])
        out.extend(rows)
        next_url = None if enough is not None and enough(rows) else data.get("next")

    return out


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


def earliest(values: Iterable[str | None]) -> datetime | None:
    """The earliest of provider timestamps, as naive UTC; None when there is none."""
    found = [t for t in (parse_utc(v) for v in values) if t is not None]

    return min(found) if found else None


def older_than(
    since: datetime | None, field: str
) -> Callable[[list[Any]], bool] | None:
    """For a listing sorted by `field` newest first: a page whose last row is older than `since` is the last one needed."""
    if since is None:
        return None

    def enough(rows: list[Any]) -> bool:
        last = parse_utc((rows[-1] or {}).get(field)) if rows else None

        return last is not None and last < since

    return enough
