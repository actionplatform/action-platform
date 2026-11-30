"""What an installation of the platform's GitHub App lacks, and the page where the app's owner adds it."""

from __future__ import annotations

from functools import lru_cache
from typing import Any
from urllib.parse import quote

from action_platform.core import github_permissions
from app.repositories.integrations import OAuthAppsReads
from app.services.integrations.hosts.access import Probe
from app.services.integrations.hosts.scopes import PERMISSION_RANK

ORGANIZATION_ONLY = {"members", "organization_projects"}


def missing(
    held: dict[str, str], needs: dict[str, str], skip: set[str] | None = None
) -> list[tuple[str, str]]:
    return [
        (name, level)
        for name, level in needs.items()
        if name not in (skip or set())
        and PERMISSION_RANK.get(held.get(name, "none"), 0) < PERMISSION_RANK[level]
    ]


@lru_cache(maxsize=32)
def permissions_url(slug: str) -> str | None:
    status, app = Probe({"accept": "application/vnd.github+json"}).get(
        f"https://api.github.com/apps/{quote(slug, safe='')}"
    )
    owner = (app or {}).get("owner") or {}

    if status != 200 or not owner.get("login"):
        return None

    if owner.get("type") == "Organization":
        return f"https://github.com/organizations/{owner['login']}/settings/apps/{slug}/permissions"

    return f"https://github.com/settings/apps/{slug}/permissions"


def remedy(url: str | None) -> str:
    where = (
        f"Update the app's permissions on GitHub: {url}"
        if url
        else "Update the app's permissions on GitHub (Settings, Developer settings, GitHub Apps, Permissions & events)"
    )

    return f"{where}. The organization owner must accept the new permissions on the installation."


def problem(account: str, lacking: list[tuple[str, str]], url: str | None) -> str:
    names = ", ".join(github_permissions.label(n, lv) for n, lv in lacking)

    return f"{account}: Permissions missing: {names}. {remedy(url)}"


def explain(error: Exception, slug: str | None) -> str:
    return f"{error} {remedy(permissions_url(slug) if slug else None)}"


def explain_for(
    database: Any, sealer: Any, error: Exception, organization_id: str | None
) -> str:
    """`explain` with the slug of the organization's GitHub App, read from the database when there is one."""
    slug = None

    if database is not None and organization_id:
        with database.session() as session:
            found = OAuthAppsReads(session, sealer).oauth_app(organization_id, "github")
            slug = found.slug if found else None

    return explain(error, slug)
