"""`variants/<target>/...` inside an upload: files that replace the canonical ones for one target."""

from __future__ import annotations

from action_platform.core.hub.targets.models import Package

PREFIX = "variants/"


def declared(package: Package) -> list[str]:
    """The targets the package carries a variant for."""
    found = {
        path[len(PREFIX) :].split("/", 1)[0]
        for path in package
        if path.startswith(PREFIX) and path.count("/") >= 2
    }

    return sorted(found)


def resolve(package: Package, target: str) -> dict[str, bytes]:
    """The canonical files with the `target` variant laid over them and every variant folder removed."""
    resolved = {
        path: content
        for path, content in package.items()
        if not path.startswith(PREFIX)
    }
    own = f"{PREFIX}{target}/"

    for path, content in package.items():
        if path.startswith(own) and len(path) > len(own):
            resolved[path[len(own) :]] = content

    return resolved
