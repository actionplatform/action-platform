"""An app's platform.toml: read, write, clouds, services, commits."""

from __future__ import annotations

from action_platform.remote.resources.base import (
    Resource,
    _as,
    in_session,
)
from action_platform.remote.schemas import (
    Committed,
    ConfigurationChanged,
    ManifestText,
)


class ConfigurationAPI(Resource):
    def manifest(self, id: str) -> ManifestText:
        return _as(ManifestText, self._call("GET", f"projects/-/apps/{id}/manifest"))

    def write_manifest(self, id: str, content: str) -> ConfigurationChanged:
        return _as(
            ConfigurationChanged,
            self._call("PUT", f"projects/-/apps/{id}/manifest", {"content": content}),
        )

    def export_manifest(self, id: str) -> ConfigurationChanged:
        return _as(
            ConfigurationChanged,
            self._call("POST", f"projects/-/apps/{id}/manifest/export"),
        )

    def set_cloud(
        self, id: str, target: str, source: str | None = None
    ) -> ConfigurationChanged:
        return _as(
            ConfigurationChanged,
            self._call(
                "PUT",
                f"projects/-/apps/{id}/cloud",
                {"target": target, "source": source},
            ),
        )

    def add_service(
        self,
        id: str,
        name: str,
        provider: str | None = None,
        source: str | None = None,
    ) -> ConfigurationChanged:
        return _as(
            ConfigurationChanged,
            self._call(
                "POST",
                f"projects/-/apps/{id}/services",
                {"name": name, "provider": provider, "source": source},
            ),
        )

    def commit(
        self,
        id: str,
        message: str,
        push: bool = False,
        branch: dict | None = None,
        pull_request: bool = False,
        session_id: str | None = None,
    ) -> Committed:
        return _as(
            Committed,
            self._call(
                "POST",
                f"projects/-/apps/{id}/commit",
                in_session(
                    {
                        "message": message,
                        "push": push,
                        "branch": branch,
                        "pull_request": pull_request,
                    },
                    session_id,
                ),
            ),
        )
