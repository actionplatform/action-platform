import re
from typing import Any

from app.core.access.rules import Rule
from app.core.db.models import App, Organization
from app.services.access.directory import AccessDirectory
from app.services.integrations.hosts import HostCredentials

SOURCE_BODY = re.compile(r"^apps/(init|[^/]+/(cloud|services))$")


def enrich(
    directory: AccessDirectory,
    organization: Organization | None,
    app: App | None,
    path: str,
    parsed: dict[str, Any],
    rule: Rule,
) -> dict[str, Any]:
    """What the workspace routes need from the database: template sources by name, the source host's credentials and the organization's commit identity."""

    if organization is None:
        return parsed

    if SOURCE_BODY.match(path) and isinstance(parsed.get("source"), str | dict):
        parsed["source"] = directory.owned_source_spec(
            organization.id, parsed["source"]
        )

    if rule.credentials and not parsed.get("credentials"):
        parsed["credentials"] = credentials_for(
            directory, organization, app, parsed, rule.as_app
        )

    return parsed


def credentials_for(
    directory: AccessDirectory,
    organization: Organization,
    app: App | None,
    parsed: dict[str, Any],
    as_app: bool = False,
) -> dict[str, Any]:
    """The host token for the app, else for the body's repository url, with the organization's commit identity; `as_app` asks for the one that writes branches, tags and merges."""
    hosts = HostCredentials(directory)
    url = parsed.get("url")
    found = (
        hosts.for_app(organization.id, app, with_author=True, as_app=as_app)
        if app is not None
        else hosts.for_url(
            organization.id, url if isinstance(url, str) else None, with_author=True
        )
    )

    return found.model_dump(exclude_none=True) if found else {}
