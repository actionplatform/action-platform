"""What publishing and installing a hub package read from the package itself: its kind, manifest, slug, the digest it must match and the pip spec of a plugin."""

from __future__ import annotations

from pathlib import Path

from action_platform.core.exception import ActionPlatformError
from action_platform.core.hub import package as packages, targets
from action_platform.core.hub.lint import Report, lint
from action_platform.core.hub.lint.context import MANIFESTS, Context
from action_platform.core.hub.lint.rules.common import unsafe


def kind_of(package: dict[str, bytes]) -> str:
    """The kind a package's root manifest declares: skill, plugin or asset."""
    for kind, manifest in MANIFESTS.items():
        if manifest in package:
            return kind

    raise ActionPlatformError(
        f"no manifest at the root: expected {', '.join(MANIFESTS.values())}"
    )


def manifest_of(kind: str, package: dict[str, bytes]) -> dict:
    return Context.build(kind, package).manifest or {}


def slug_of(manifest: dict, folder: Path | None = None) -> str:
    """The manifest's name; without one, the folder's."""
    name = manifest.get("name")

    if isinstance(name, str) and name:
        return name

    if folder is None:
        raise ActionPlatformError("the manifest names no package")

    return folder.resolve().name


def verified(
    content: bytes, claimed: str | None, planned: str, slug: str, version: str
) -> dict[str, bytes]:
    """The files of a download whose sha256 is the one the platform planned and the one it sent; anything else is refused."""
    actual = packages.sha256(content)

    if actual != planned or (claimed and claimed != actual):
        raise ActionPlatformError(
            f"sha256 mismatch for {slug} {version}: planned {planned}, "
            f"received {actual}; nothing was written"
        )

    return packages.unpack(content)


def plugin_spec(manifest: dict) -> str:
    pypi = manifest.get("pypi")
    version = manifest.get("version")

    if not isinstance(pypi, str) or not pypi:
        raise ActionPlatformError("the plugin manifest names no PyPI package")

    return f"{pypi}=={version}" if isinstance(version, str) and version else pypi


def inline(files: dict[str, str]) -> dict[str, bytes]:
    """A package given as relative path to UTF-8 text; an unsafe path or a package over the size limit is refused."""
    if not files:
        raise ActionPlatformError("the package has no files")

    bad = sorted(path for path in files if unsafe(path))

    if bad:
        raise ActionPlatformError(
            f"a file path escapes the package: {', '.join(bad[:5])}"
        )

    package = {path: text.encode("utf-8") for path, text in files.items()}

    if sum(map(len, package.values())) > packages.MAX_BYTES:
        raise ActionPlatformError(
            f"the package is larger than {packages.MAX_BYTES} bytes"
        )

    return package


def reports(
    kind: str,
    package: dict[str, bytes],
    chosen: list[str] | None,
    minimum: int,
    slug: str,
    previous: str | None = None,
) -> dict[str, Report]:
    """One report per target for a skill, one for the kind otherwise; a target on a plugin or asset is refused."""
    if kind != "skill":
        if chosen:
            raise ActionPlatformError("a target applies to skills only")

        return {kind: lint(kind, package, minimum, slug, previous)}

    return targets.lint_targets(
        package, chosen or None, minimum, slug, previous
    ).targets
