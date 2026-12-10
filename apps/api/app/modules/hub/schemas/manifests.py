"""The manifest each kind of package carries: SKILL.md frontmatter, plugin.json or asset.json."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.modules.hub.models import Kind


class Manifest(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str = Field(min_length=1)
    description: str = ""
    version: str | None = None


class SkillManifest(Manifest):
    description: str = Field(min_length=1)


class PluginManifest(Manifest):
    version: str = Field(min_length=1)
    pypi: str | None = None
    min_core: str | None = None
    needs: list[str] = []


class AssetManifest(Manifest):
    name: str = ""
    type: str = Field(min_length=1)
    mime: str = Field(min_length=1)
    main: str | None = None
    files: list[str] = []


MANIFESTS: dict[Kind, type[Manifest]] = {
    Kind.SKILL: SkillManifest,
    Kind.PLUGIN: PluginManifest,
    Kind.ASSET: AssetManifest,
}


class ManifestError(ValueError):
    pass


def manifest_of(kind: Kind, data: dict[str, Any] | None) -> Manifest:
    """The manifest of a `kind` package, validated; `ManifestError` says what is wrong."""
    try:
        return MANIFESTS[kind].model_validate(data or {})
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in e['loc']) or 'manifest'}: {e['msg']}"
            for e in error.errors()
        )

        raise ManifestError(f"{kind.value} manifest: {problems}") from error
