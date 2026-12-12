"""Plugins on the hosted platform: the ones the image bundles, discovered through their entry points, and the database-backed options each organization keeps for them."""

from __future__ import annotations

import re
import time
from typing import Any

from action_platform.plugins import registry
from app.core.auth.crypto import Sealer
from app.core.errors import NotFound
from app.services.integrations.plugins.checks import checkable
from app.services.integrations.plugins.kinds import kinds_by_package
from app.services.integrations.plugins.options import DbOptions
from app.services.templates import plugins_index

UNREADABLE_FOR = 60.0
unreadable_until = 0.0


def parts(version: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", version.split("-", maxsplit=1)[0]))


def newer(latest: str, installed: str) -> bool:
    return bool(latest and installed) and parts(latest) > parts(installed)


class PluginManager:
    def __init__(self, database: Any, sealer: Sealer | None = None) -> None:
        self.database = database
        self.sealer = sealer

    def options(self, slug: str, organization_id: str = "") -> DbOptions:
        """The options of a plugin this image runs; any other slug is refused, since only a loaded plugin says which of its keys are secrets to seal."""
        if slug not in {row["slug"] for row in registry.installed().rows()}:
            raise NotFound(f"no plugin {slug!r} in this image")

        return DbOptions(self.database, slug, organization_id, self.sealer)

    def checks(self, slug: str) -> bool:
        """Whether the plugin this image runs can tell if an organization's options work."""
        return any(
            r.slug == slug and checkable(r.plugin)
            for r in registry.installed().enabled()
        )

    def latest(self) -> dict[str, str]:
        """The newest version of each plugin the index publishes, by slug; empty while the index cannot be read."""
        global unreadable_until

        if time.monotonic() < unreadable_until:
            return {}

        published = plugins_index.get()

        if published is None:
            unreadable_until = time.monotonic() + UNREADABLE_FOR

            return {}

        return {
            str(p.get("name")): str(p.get("latest") or "")
            for p in published.get("plugins", [])
            if isinstance(p, dict)
        }

    def catalog(self) -> dict:
        plugins = registry.installed()
        capable = {r.slug for r in plugins.enabled() if checkable(r.plugin)}
        latest = self.latest()
        kinds = kinds_by_package()

        return {
            "plugins": [
                {
                    "slug": row["slug"],
                    "name": row["name"],
                    "package": row["package"],
                    "version": row["version"],
                    "description": row["description"],
                    "min_core": row["min_core"],
                    "needs": row["needs"],
                    "options": row["options"],
                    "error": None,
                    "checks": row["slug"] in capable,
                    "kinds": kinds.get(row["package"], []),
                    "latest": latest.get(row["slug"], ""),
                    "update_available": newer(
                        latest.get(row["slug"], ""), row["version"]
                    ),
                }
                for row in plugins.rows()
            ]
            + [
                {
                    "slug": slug,
                    "name": slug,
                    "package": "",
                    "version": "",
                    "description": "",
                    "min_core": "",
                    "needs": [],
                    "options": [],
                    "error": why,
                }
                for slug, why in sorted(registry.FAILURES.items())
            ]
        }
