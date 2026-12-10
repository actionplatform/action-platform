"""What the rules read: the package, its parsed manifest and the previous version."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field

from action_platform.core.hub.lint import frontmatter

MANIFESTS = {"skill": "SKILL.md", "plugin": "plugin.json", "asset": "asset.json"}


@dataclass
class Context:
    kind: str
    package: Mapping[str, bytes]
    slug: str | None = None
    previous: str | None = None
    manifest: dict | None = None
    manifest_error: str | None = None
    body: str = ""
    cache: dict = field(default_factory=dict)

    @classmethod
    def build(
        cls,
        kind: str,
        package: Mapping[str, bytes],
        slug: str | None = None,
        previous: str | None = None,
    ) -> Context:
        context = cls(kind, package, slug, previous)
        context.load()

        return context

    @property
    def manifest_path(self) -> str:
        return MANIFESTS[self.kind]

    @property
    def paths(self) -> list[str]:
        return sorted(self.package)

    @property
    def total_size(self) -> int:
        return sum(len(content) for content in self.package.values())

    def text(self, path: str) -> str:
        return self.package[path].decode("utf-8", errors="replace")

    def has(self, path: str) -> bool:
        return path in self.package

    def load(self) -> None:
        path = self.manifest_path

        if path not in self.package:
            self.manifest_error = f"{path} is missing"

            return

        try:
            text = self.package[path].decode("utf-8")

            if self.kind == "skill":
                block, self.body = frontmatter.split(text)
                self.manifest = frontmatter.parse(block)
            else:
                self.manifest = self.json_object(text)
        except (UnicodeDecodeError, frontmatter.FrontmatterError, ValueError) as error:
            self.manifest_error = f"{path} cannot be read: {error}"

    @staticmethod
    def json_object(text: str) -> dict:
        data = json.loads(text)

        if not isinstance(data, dict):
            raise ValueError("the manifest must be a JSON object")

        return data
