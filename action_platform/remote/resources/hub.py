"""The hub: the skills, plugins and assets an organization publishes, their versions and installs."""

from __future__ import annotations

import base64

from action_platform.remote.resources.base import Resource, _as, _segment
from action_platform.remote.schemas import (
    HubDownload,
    HubInstallPlan,
    HubItem,
    HubItemDetail,
    HubItems,
    HubPublished,
    HubVersion,
)


class HubAPI(Resource):
    def hub_items(
        self,
        kind: str | None = None,
        scope: str | None = None,
        target: str | None = None,
        q: str | None = None,
        organization: str | None = None,
    ) -> HubItems:
        return _as(
            HubItems,
            self._call(
                "GET",
                "hub/items",
                None,
                organization,
                kind=kind,
                scope=scope,
                target=target,
                q=q,
            ),
        )

    def hub_item(self, item: str, organization: str | None = None) -> HubItemDetail:
        return _as(
            HubItemDetail,
            self._call("GET", f"hub/items/{_segment(item)}", None, organization),
        )

    def hub_create_item(self, body: dict, organization: str | None = None) -> HubItem:
        return _as(HubItem, self._call("POST", "hub/items", body, organization))

    def hub_publish(
        self,
        item: str,
        version: str,
        content: bytes,
        sha256: str,
        targets: list[str] | None = None,
        changelog: str = "",
        organization: str | None = None,
    ) -> HubPublished:
        body = {
            "version": version,
            "changelog": changelog,
            "targets": targets or [],
            "content": base64.b64encode(content).decode("ascii"),
            "sha256": sha256,
        }

        return _as(
            HubPublished,
            self._call(
                "POST", f"hub/items/{_segment(item)}/versions", body, organization
            ),
        )

    def hub_download(
        self, item: str, version: str, organization: str | None = None
    ) -> HubDownload:
        return _as(
            HubDownload,
            self._call(
                "GET",
                f"hub/items/{_segment(item)}/versions/{_segment(version)}/download",
                None,
                organization,
            ),
        )

    def hub_yank(
        self, item: str, version: str, organization: str | None = None
    ) -> HubVersion:
        return _as(
            HubVersion,
            self._call(
                "POST",
                f"hub/items/{_segment(item)}/versions/{_segment(version)}/yank",
                None,
                organization,
            ),
        )

    def hub_preview_install(
        self,
        item: str,
        target: str,
        version: str | None = None,
        organization: str | None = None,
    ) -> HubInstallPlan:
        return _as(
            HubInstallPlan,
            self._call(
                "POST",
                f"hub/items/{_segment(item)}/install:preview",
                {"target": target, "version": version},
                organization,
            ),
        )

    def hub_install(
        self,
        item: str,
        target: str,
        version: str | None = None,
        organization: str | None = None,
    ) -> HubInstallPlan:
        return _as(
            HubInstallPlan,
            self._call(
                "POST",
                f"hub/items/{_segment(item)}/install",
                {"target": target, "version": version},
                organization,
            ),
        )
