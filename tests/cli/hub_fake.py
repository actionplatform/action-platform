"""An in-memory hub standing in for the platform: the items, versions and archives a CLI test publishes and installs."""

from __future__ import annotations

from datetime import datetime, timezone

from action_platform.core.exception import ActionPlatformError
from action_platform.core.hub import package as packages
from action_platform.remote.schemas import (
    HubDownload,
    HubInstallPlan,
    HubItem,
    HubItemDetail,
    HubItems,
    HubPublished,
    HubVersion,
)

BODY = (
    "# PDF\n\nExtract text and tables from PDF files with the bundled extractor. "
    "It reads every page, keeps the layout of tables and returns plain text that "
    "is ready to search.\n\n## When to use\n\nWhen a PDF, a form or a scanned "
    "document must be read.\n\n## Steps\n\n1. Run the extractor on the file.\n"
    "2. Read the output.\n"
)
SKILL = (
    "---\nname: pdf\ndescription: Extract text and tables from PDF files. Use when "
    "the user mentions PDFs, forms or document extraction.\nversion: 1.0.0\n---\n\n"
    + BODY
)
CHANGELOG = "# Changelog\n\n## 1.0.0\n\n- First release.\n"


def skill_files(version: str = "1.0.0") -> dict[str, bytes]:
    return {
        "SKILL.md": SKILL.replace("1.0.0", version, 1).encode(),
        "CHANGELOG.md": CHANGELOG.encode(),
        "scripts/extract.py": b"print('extract')\n",
    }


class FakeHub:
    def __init__(self) -> None:
        self.items: list[HubItem] = []
        self.versions: dict[str, list[HubVersion]] = {}
        self.archives: dict[tuple[str, str], bytes] = {}
        self.calls: list[tuple] = []
        self.tamper = False

    def _row(self, item: str) -> HubItem:
        for row in self.items:
            if row.id == item:
                return row

        raise ActionPlatformError("404: item not found")

    def hub_items(self, kind=None, scope=None, target=None, q=None, organization=None):
        self.calls.append(("items", kind, scope, target, q))
        rows = [
            row
            for row in self.items
            if (kind is None or row.kind == kind)
            and (scope is None or row.scope == scope)
            and (target is None or target in row.targets)
            and (q is None or q in row.slug or q in row.description)
        ]

        return HubItems(items=rows)

    def hub_item(self, item, organization=None):
        self.calls.append(("item", item))
        row = self._row(item)
        versions = list(reversed(self.versions.get(item, [])))

        return HubItemDetail(**row.model_dump(), versions=versions)

    def hub_create_item(self, body, organization=None):
        self.calls.append(("create", body))
        row = HubItem(
            id=f"i{len(self.items) + 1}",
            kind=body["kind"],
            scope="organization",
            slug=body["slug"],
            name=body["name"],
            description=body["description"],
            project_id=body.get("project_id"),
            app_id=body.get("app_id"),
        )
        self.items.append(row)

        return row

    def hub_publish(
        self,
        item,
        version,
        content,
        sha256,
        targets=None,
        changelog="",
        organization=None,
    ):
        self.calls.append(("publish", item, version, targets))
        row = self._row(item)
        made = HubVersion(
            id=f"v{len(self.archives) + 1}",
            version=version,
            changelog=changelog,
            targets=targets or [],
            manifest={},
            sha256=packages.sha256(content),
            size=len(content),
            quality_score=90,
            created_at=datetime.now(timezone.utc),
        )
        self.versions.setdefault(item, []).append(made)
        self.archives[(item, version)] = content
        row.latest = version
        row.quality_score = 90
        row.targets = targets or []

        return HubPublished(version=made, report={})

    def _version(self, item: str, version: str | None) -> HubVersion:
        rows = [v for v in self.versions.get(item, []) if v.yanked_at is None]

        if version is None:
            return rows[-1]

        return next(v for v in self.versions[item] if v.version == version)

    def hub_download(self, item, version, organization=None):
        self.calls.append(("download", item, version))
        content = self.archives[(item, version)]
        digest = packages.sha256(content)

        if self.tamper:
            content = content + b"x"

        return HubDownload(content=content, sha256=digest)

    def hub_yank(self, item, version, organization=None):
        self.calls.append(("yank", item, version))
        row = self._version(item, version)
        row.yanked_at = datetime.now(timezone.utc)

        return row

    def _plan(self, item, target, version, dry_run):
        row = self._row(item)
        found = self._version(item, version)

        return HubInstallPlan(
            item_id=item,
            slug=row.slug,
            kind=row.kind,
            version=found.version,
            sha256=found.sha256,
            size=found.size,
            target=target,
            files=sorted(packages.unpack(self.archives[(item, found.version)])),
            dry_run=dry_run,
        )

    def hub_preview_install(self, item, target, version=None, organization=None):
        self.calls.append(("preview", item, target, version))

        return self._plan(item, target, version, True)

    def hub_install(self, item, target, version=None, organization=None):
        self.calls.append(("install", item, target, version))

        return self._plan(item, target, version, False).model_copy(
            update={"install_id": "n1"}
        )
