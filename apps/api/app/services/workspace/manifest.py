"""`platform.toml` and `LAST_VERSION` of a clone, as the API answers them."""

from collections.abc import Callable
from pathlib import Path

import tomllib

from action_platform.core.files import CONFIG_FILE, LAST_VERSION_FILE
from action_platform.core.flow.local.repository import Repository
from app.core.errors import Invalid
from app.services.workspace.links import links_of


def describe(data: dict, last_version: Callable[[str], str | None]) -> dict:
    """The tables the app page shows, with what LAST_VERSION says at the root and at each `[components.<name>] path`."""
    return {
        "project": dict(data.get("project", {})),
        "source_host": data.get("source_host", {}),
        "deploy": data.get("deploy", {}),
        "release": data.get("release", {}),
        "services": data.get("services", {}),
        "links": links_of(data),
        "last_version": last_version(""),
        "components": [
            {
                "name": name,
                "path": str(spec.get("path") or ""),
                "last_version": last_version(str(spec.get("path") or "")),
            }
            for name, spec in data.get("components", {}).items()
            if isinstance(spec, dict)
        ],
    }


class AppManifest:
    def __init__(self, root: Path, data: dict | None = None) -> None:
        self.root = root
        self.path = root / CONFIG_FILE
        self.data = data

    def as_dict(self) -> dict:
        """The tables the platform keeps for the app when given, the clone's file otherwise."""
        if self.data is not None:
            data = self.data
        elif self.path.exists():
            data = tomllib.loads(self.path.read_text(encoding="utf-8"))
        else:
            raise Invalid(f"{CONFIG_FILE} not found in {self.root}")

        return describe(data, lambda path: self.last_version(self.root / path))

    def last_version(self, root: Path | None = None) -> str | None:
        """What LAST_VERSION says — 0.0.0 while the repository has no version tag."""
        last = (root or self.root) / LAST_VERSION_FILE

        if not last.exists():
            return None

        tagged = (
            Repository(self.root).has_tag("v[0-9]*")
            if (self.root / ".git").exists()
            else True
        )

        return last.read_text(encoding="utf-8").strip() if tagged else "0.0.0"
