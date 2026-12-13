"""Installation deliveries from the GitHub App: each one GitHub sends about where the app is installed bumps the installations version of the organizations that keep it."""

from __future__ import annotations

import json

from app.repositories.integrations import OAuthAppsWrites

INSTALLATION_EVENTS = {
    "installation": frozenset(
        {"created", "deleted", "suspend", "unsuspend", "new_permissions_accepted"}
    ),
    "installation_repositories": frozenset({"added", "removed"}),
}


def action_of(body: bytes) -> str:
    try:
        payload = json.loads(body or b"{}")
    except ValueError:
        return ""

    return str(payload.get("action") or "") if isinstance(payload, dict) else ""


class InstallationEvents:
    def __init__(self, writes: OAuthAppsWrites) -> None:
        self.writes = writes

    def received(
        self, organization_ids: frozenset[str], event: str, body: bytes
    ) -> bool:
        """Whether the delivery changed an installation; when it did, the version of every organization in `organization_ids` moves on."""
        if action_of(body) not in INSTALLATION_EVENTS.get(event, frozenset()):
            return False

        self.writes.bump_installations_version(organization_ids, "github")

        return True
