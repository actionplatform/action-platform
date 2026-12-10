"""The `gemini` target: Agent Skills for Gemini CLI (spec in docs/hub_targets/gemini.md)."""

from __future__ import annotations

import re
from pathlib import Path

from action_platform.core.hub.lint.context import Context
from action_platform.core.hub.lint.models import Rule, Severity
from action_platform.core.hub.targets.models import Adapter, Package, Scope

NAME_MAX = 64
DESCRIPTION_MAX = 1024
COMPATIBILITY_MAX = 500
BODY_LINES = 500
NAME_SHAPE = re.compile(r"^[a-z0-9-]+$")
STANDARD_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}
HUB_KEYS = {"version", "targets"}
KNOWN_KEYS = STANDARD_KEYS | HUB_KEYS


def text(context: Context, key: str) -> str | None:
    value = (context.manifest or {}).get(key)

    return value if isinstance(value, str) else None


def skill_md(context: Context) -> str | None:
    if context.has("SKILL.md"):
        return None

    return "SKILL.md is not at the root of the skill folder"


def readable(context: Context) -> str | None:
    if not context.has("SKILL.md"):
        return None

    return context.manifest_error


def name_present(context: Context) -> str | None:
    if context.manifest is None:
        return None

    value = text(context, "name")

    return None if value and value.strip() else "name is missing or empty"


def name_shape(context: Context) -> str | None:
    name = text(context, "name")

    if name is None:
        return None

    problems = []

    if len(name) > NAME_MAX:
        problems.append(f"{len(name)} characters, the limit is {NAME_MAX}")

    if not NAME_SHAPE.match(name):
        problems.append("only lowercase letters, numbers and hyphens are allowed")

    return "; ".join(problems) or None


def description_present(context: Context) -> str | None:
    if context.manifest is None:
        return None

    value = text(context, "description")

    return None if value and value.strip() else "description is missing or empty"


def description_length(context: Context) -> str | None:
    value = text(context, "description") or ""

    if len(value) > DESCRIPTION_MAX:
        return f"{len(value)} characters, the limit is {DESCRIPTION_MAX}"

    return None


def compatibility_length(context: Context) -> str | None:
    value = text(context, "compatibility") or ""

    if len(value) > COMPATIBILITY_MAX:
        return f"{len(value)} characters, the limit is {COMPATIBILITY_MAX}"

    return None


def name_slug(context: Context) -> str | None:
    name = text(context, "name")

    if name is None or context.slug is None or name == context.slug:
        return None

    return f"name {name!r} differs from the folder {context.slug!r}"


def unknown_keys(context: Context) -> str | None:
    unknown = sorted(set(context.manifest or {}) - KNOWN_KEYS)

    return ", ".join(unknown) if unknown else None


def body_length(context: Context) -> str | None:
    lines = len(context.body.splitlines())

    if lines > BODY_LINES:
        return f"{lines} lines, the guidance is {BODY_LINES}"

    return None


RULES = (
    Rule(
        "gemini-skill-md",
        Severity.HARD,
        0,
        "SKILL.md is required at the root of the skill folder",
        "Put SKILL.md in the root of the package",
        skill_md,
    ),
    Rule(
        "gemini-frontmatter",
        Severity.HARD,
        0,
        "SKILL.md frontmatter cannot be read",
        "Start SKILL.md with a YAML block between '---' lines",
        readable,
    ),
    Rule(
        "gemini-name-present",
        Severity.HARD,
        0,
        "name is required and must not be empty",
        "Add a name that matches the skill folder",
        name_present,
    ),
    Rule(
        "gemini-name-shape",
        Severity.HARD,
        0,
        "name must be at most 64 characters of lowercase letters, numbers and hyphens",
        "Rename the skill, for example 'pdf-processing'",
        name_shape,
    ),
    Rule(
        "gemini-description-present",
        Severity.HARD,
        0,
        "description is required and must not be empty",
        "Say what the skill does and when Gemini should use it",
        description_present,
    ),
    Rule(
        "gemini-description-length",
        Severity.HARD,
        0,
        "description is longer than 1,024 characters",
        "Shorten the description",
        description_length,
    ),
    Rule(
        "gemini-compatibility-length",
        Severity.HARD,
        0,
        "compatibility is longer than 500 characters",
        "Shorten compatibility",
        compatibility_length,
    ),
    Rule(
        "gemini-name-slug",
        Severity.SOFT,
        2,
        "name should match the skill folder name",
        "Rename the skill or its folder so both match",
        name_slug,
    ),
    Rule(
        "gemini-unknown-keys",
        Severity.SOFT,
        2,
        "frontmatter keys Gemini CLI does not read are ignored",
        "Remove the keys or move them under metadata",
        unknown_keys,
    ),
    Rule(
        "gemini-body-length",
        Severity.SOFT,
        3,
        "SKILL.md is longer than the recommended 500 lines",
        "Move detail into reference files linked from SKILL.md",
        body_length,
    ),
)


class GeminiAdapter(Adapter):
    name = "gemini"
    rules = RULES

    def render(self, package: Package) -> dict[str, bytes]:
        """Gemini reads the canonical folder as it is: SKILL.md plus its files."""
        return dict(package)

    def install_path(self, scope: Scope, slug: str, root: Path | None = None) -> Path:
        """`~/.gemini/skills/<slug>` for the user, `<root>/.gemini/skills/<slug>` for the project."""
        base = Path.home() if Scope(scope) is Scope.USER else (root or Path.cwd())

        return base / ".gemini" / "skills" / slug


GEMINI = GeminiAdapter()
