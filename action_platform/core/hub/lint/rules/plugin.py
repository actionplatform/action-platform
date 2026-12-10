"""Plugin rules: plugin.json with needs[], min_core, an apx- PyPI package, a README and a version."""

from __future__ import annotations

import re

from action_platform.core.hub.lint.context import Context
from action_platform.core.hub.lint.models import Rule, Severity
from action_platform.core.hub.lint.rules.common import COMMON
from action_platform.core.release.versioning import Version

ALLOWED_KEYS = {
    "name",
    "version",
    "description",
    "pypi",
    "min_core",
    "needs",
    "author",
    "repo",
    "license",
    "tags",
}
NEED = re.compile(r"^(net|env|tool):\s*\S")
CORE = re.compile(r"^\d+\.\d+(?:\.\d+)?$")
PYPI = re.compile(r"^apx-[a-z0-9]+(?:-[a-z0-9]+)*$")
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

    if (
        not isinstance(context.manifest.get("name"), str)
        or not context.manifest["name"]
    ):
        problems.append("name must be a non-empty string")

    for key in ("pypi", "min_core", "description", "author", "repo", "license"):
        if key in context.manifest and not isinstance(context.manifest[key], str):
            problems.append(f"{key} must be a string")

    for key in ("needs", "tags"):
        value = context.manifest.get(key)

        if key in context.manifest and not (
            isinstance(value, list) and all(isinstance(item, str) for item in value)
        ):
            problems.append(f"{key} must be a list of strings")

    return "; ".join(problems) or None


def version_semver(context: Context) -> str | None:
    if context.manifest is None:
        return None

    version = context.manifest.get("version")

    if not isinstance(version, str) or not Version.is_valid(version):
        return f"{version!r} is not semver"

    return None


def needs_declared(context: Context) -> str | None:
    needs = meta(context).get("needs")

    if isinstance(needs, list) and needs:
        return None

    return "needs[] is missing or empty"


def needs_valid(context: Context) -> str | None:
    needs = meta(context).get("needs")

    if not isinstance(needs, list) or not needs:
        return "needs[] is missing or empty"

    bad = [item for item in needs if not isinstance(item, str) or not NEED.match(item)]

    return ", ".join(str(item) for item in bad[:5]) if bad else None


def min_core(context: Context) -> str | None:
    value = meta(context).get("min_core")

    if isinstance(value, str) and CORE.match(value):
        return None

    return "min_core is missing or not a version like 0.53"


def pypi(context: Context) -> str | None:
    value = meta(context).get("pypi")

    if isinstance(value, str) and PYPI.match(value):
        return None

    return f"{value!r} is not an apx- package name"


def readme(context: Context) -> str | None:
    for path in ("README.md", "README.rst", "README.txt", "README"):
        if context.has(path) and context.text(path).strip():
            return None

    return "README is missing or empty"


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
        "plugin.json is missing or invalid",
        "Add a valid JSON object as plugin.json at the package root",
        manifest_present,
    ),
    Rule(
        "manifest-schema",
        Severity.HARD,
        0,
        "plugin.json is outside the schema",
        "Keep only the allowed keys: " + ", ".join(sorted(ALLOWED_KEYS)),
        schema,
    ),
    Rule(
        "version-not-semver",
        Severity.HARD,
        0,
        "version is missing or not a semantic version",
        "Use MAJOR.MINOR.PATCH, for example 1.2.0",
        version_semver,
    ),
    Rule(
        "needs-declared",
        Severity.SOFT,
        20,
        "needs[] is not declared",
        "List what the plugin reaches: net:, env: and tool: entries",
        needs_declared,
    ),
    Rule(
        "needs-valid",
        Severity.SOFT,
        20,
        "needs[] has invalid entries",
        "Start each entry with net:, env: or tool: followed by the value",
        needs_valid,
    ),
    Rule(
        "min-core",
        Severity.SOFT,
        15,
        "min_core is missing or invalid",
        "Set min_core to the oldest core version the plugin supports, for example 0.53",
        min_core,
    ),
    Rule(
        "pypi-prefix",
        Severity.SOFT,
        20,
        "pypi must be a package named apx-*",
        "Publish the plugin on PyPI as apx-<name>",
        pypi,
    ),
    Rule(
        "readme",
        Severity.SOFT,
        15,
        "README is missing",
        "Add a README.md describing the plugin",
        readme,
    ),
    Rule(
        "description",
        Severity.SOFT,
        10,
        "description is missing or too short",
        "Describe what the plugin does in 20 or more characters",
        description,
    ),
)
