"""Asset rules: asset.json with a type and a mime, a size inside the limit, a main file and a description."""

from __future__ import annotations

import re

from action_platform.core.hub.lint.context import Context
from action_platform.core.hub.lint.models import Rule, Severity
from action_platform.core.hub.lint.rules.common import COMMON
from action_platform.core.release.versioning import Version

ALLOWED_KEYS = {
    "name",
    "type",
    "mime",
    "description",
    "version",
    "main",
    "files",
    "targets",
    "tags",
}
MIME = re.compile(r"^[a-z]+/[a-z0-9][a-z0-9.+-]*$")
TYPE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_BYTES = 5 * 1024 * 1024
DESCRIPTION_MIN = 20


def meta(context: Context) -> dict:
    return context.manifest or {}


def manifest_present(context: Context) -> str | None:
    return context.manifest_error if context.manifest is None else None


def schema(context: Context) -> str | None:
    if context.manifest is None:
        return None

    problems = []
    unknown = sorted(set(context.manifest) - ALLOWED_KEYS)

    if unknown:
        problems.append(f"keys not allowed: {', '.join(unknown)}")

    for key in ("name", "type", "mime", "description", "version", "main"):
        if key in context.manifest and not isinstance(context.manifest[key], str):
            problems.append(f"{key} must be a string")

    for key in ("files", "targets", "tags"):
        value = context.manifest.get(key)

        if key in context.manifest and not (
            isinstance(value, list) and all(isinstance(item, str) for item in value)
        ):
            problems.append(f"{key} must be a list of strings")

    return "; ".join(problems) or None


def version_semver(context: Context) -> str | None:
    version = meta(context).get("version")

    if version is None or (isinstance(version, str) and Version.is_valid(version)):
        return None

    return f"{version!r} is not semver"


def type_declared(context: Context) -> str | None:
    value = meta(context).get("type")

    if isinstance(value, str) and TYPE.match(value):
        return None

    return "type is missing or not a lowercase word such as prompt or mcp-config"


def mime_declared(context: Context) -> str | None:
    value = meta(context).get("mime")

    if isinstance(value, str) and MIME.match(value):
        return None

    return "mime is missing or not a media type such as text/markdown"


def size_limit(context: Context) -> str | None:
    if context.total_size <= MAX_BYTES:
        return None

    return f"{context.total_size} bytes, expected {MAX_BYTES} or less"


def main_present(context: Context) -> str | None:
    main = meta(context).get("main")

    if not isinstance(main, str) or not main:
        return "main is not declared"

    return None if context.has(main) else f"{main} is not in the package"


def description(context: Context) -> str | None:
    value = meta(context).get("description")

    if isinstance(value, str) and len(value.strip()) >= DESCRIPTION_MIN:
        return None

    return f"description needs {DESCRIPTION_MIN}+ characters"


RULES = (
    *COMMON,
    Rule(
        "manifest-missing",
        Severity.HARD,
        0,
        "asset.json is missing or invalid",
        "Add a valid JSON object as asset.json at the package root",
        manifest_present,
    ),
    Rule(
        "manifest-schema",
        Severity.HARD,
        0,
        "asset.json is outside the schema",
        "Keep only the allowed keys: " + ", ".join(sorted(ALLOWED_KEYS)),
        schema,
    ),
    Rule(
        "version-not-semver",
        Severity.HARD,
        0,
        "version is not a semantic version",
        "Use MAJOR.MINOR.PATCH, for example 1.2.0",
        version_semver,
    ),
    Rule(
        "type",
        Severity.SOFT,
        25,
        "The manifest has no valid type",
        "Set type to prompt, mcp-config, agent, template or another lowercase word",
        type_declared,
    ),
    Rule(
        "mime",
        Severity.SOFT,
        25,
        "The manifest has no valid mime",
        "Set mime to the media type of the main file, for example text/markdown",
        mime_declared,
    ),
    Rule(
        "size",
        Severity.SOFT,
        15,
        "The asset is larger than 5 MiB",
        "Keep the asset under 5 MiB",
        size_limit,
    ),
    Rule(
        "main-present",
        Severity.SOFT,
        20,
        "The main file is missing",
        "Set main to a file that is in the package",
        main_present,
    ),
    Rule(
        "description",
        Severity.SOFT,
        15,
        "description is missing or too short",
        "Describe the asset in 20 or more characters",
        description,
    ),
)
