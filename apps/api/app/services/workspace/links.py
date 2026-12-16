"""The operational links of an app, declared in platform.toml as `[links]` and, per scope, `[links.scopes.<scope>]`."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from app.core.errors import Invalid
from app.core.shared.urls import web_url

LINK_KINDS = ("runbook", "logs", "metrics", "docs")
SCOPED_KINDS = ("logs", "metrics")


def check_links(data: dict) -> None:
    """Refuse a `[links]` table that names an unknown kind or holds anything but an http(s) URL."""
    table = data.get("links")

    if table is None:
        return

    if not isinstance(table, dict):
        raise Invalid("[links] must be a table")

    unknown = sorted(set(table) - set(LINK_KINDS) - {"scopes"})

    if unknown:
        raise Invalid(
            f"[links] has no kind {unknown[0]!r}: use {', '.join(LINK_KINDS)}"
        )

    for kind in LINK_KINDS:
        _checked(table.get(kind), f"links.{kind}")

    scopes = table.get("scopes", {})

    if not isinstance(scopes, dict):
        raise Invalid("[links.scopes] must be a table")

    for scope, found in scopes.items():
        if not isinstance(found, dict):
            raise Invalid(f"[links.scopes.{scope}] must be a table")

        extra = sorted(set(found) - set(SCOPED_KINDS))

        if extra:
            raise Invalid(
                f"[links.scopes.{scope}] has no kind {extra[0]!r}: use {', '.join(SCOPED_KINDS)}"
            )

        for kind in SCOPED_KINDS:
            _checked(found.get(kind), f"links.scopes.{scope}.{kind}")


def links_of(data: dict) -> list[dict[str, str | None]]:
    """Every valid link of the app, then of each scope; one that is not an http(s) URL is left out."""
    table = data.get("links")

    if not isinstance(table, dict):
        return []

    found = [
        {"kind": kind, "url": url, "scope": None}
        for kind, url in _valid(table, LINK_KINDS)
    ]
    scopes = table.get("scopes")

    if isinstance(scopes, dict):
        for scope, entry in scopes.items():
            if isinstance(entry, dict):
                found.extend(
                    {"kind": kind, "url": url, "scope": str(scope)}
                    for kind, url in _valid(entry, SCOPED_KINDS)
                )

    return found


def _valid(table: dict, kinds: tuple[str, ...]) -> Iterator[tuple[str, str]]:
    for kind in kinds:
        url = _lenient(table.get(kind))

        if url:
            yield kind, url


def _lenient(value: Any) -> str | None:
    try:
        return web_url(value, "url") if isinstance(value, str) else None
    except ValueError:
        return None


def _checked(value: Any, label: str) -> None:
    if value is None:
        return

    if not isinstance(value, str):
        raise Invalid(f"{label} must be an http or https URL")

    try:
        web_url(value, label)
    except ValueError as e:
        raise Invalid(str(e)) from None
