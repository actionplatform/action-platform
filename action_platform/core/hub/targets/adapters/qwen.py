"""The `qwen` target: Agent Skills for Qwen Code (spec in docs/hub_targets/qwen.md)."""

from __future__ import annotations

import math
import re
from pathlib import Path

from action_platform.core.hub.lint.context import Context
from action_platform.core.hub.lint.models import Rule, Severity
from action_platform.core.hub.targets.models import Adapter, Package, Scope

NAME_MAX = 64
DESCRIPTION_MAX = 1024
COMPATIBILITY_MAX = 500
BODY_LINES = 500
NAME_CHARS = re.compile(r"^[\w:.-]+$")
PORTABLE_NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
STANDARD_KEYS = {"name", "description", "license", "compatibility", "metadata"}
QWEN_KEYS = {
    "priority",
    "paths",
    "user-invocable",
    "disable-model-invocation",
    "hooks",
    "allowedTools",
}
HUB_KEYS = {"version", "targets"}
KNOWN_KEYS = STANDARD_KEYS | QWEN_KEYS | HUB_KEYS | {"allowed-tools"}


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


def name_chars(context: Context) -> str | None:
    name = text(context, "name")

    if not name or NAME_CHARS.match(name):
        return None

    return "only letters, numbers, '_', ':', '.' and '-' are allowed"


def name_portable(context: Context) -> str | None:
    name = text(context, "name")

    if not name:
        return None

    problems = []

    if len(name) > NAME_MAX:
        problems.append(f"{len(name)} characters, the standard limit is {NAME_MAX}")

    if not PORTABLE_NAME.match(name):
        problems.append(
            "the standard allows only lowercase letters, numbers and single hyphens"
        )

    return "; ".join(problems) or None


def priority_number(context: Context) -> str | None:
    value = (context.manifest or {}).get("priority")

    if value is None:
        return None

    try:
        valid = not isinstance(value, bool) and math.isfinite(float(value))
    except (TypeError, ValueError):
        valid = False

    return None if valid else f"{value!r} is not a finite number"


def allowed_tools_ignored(context: Context) -> str | None:
    if "allowed-tools" in (context.manifest or {}):
        return "allowed-tools"

    return None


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
        "qwen-skill-md",
        Severity.HARD,
        0,
        "SKILL.md is required at the root of the skill folder",
        "Put SKILL.md in the root of the package",
        skill_md,
    ),
    Rule(
        "qwen-frontmatter",
        Severity.HARD,
        0,
        "SKILL.md frontmatter cannot be read",
        "Start SKILL.md with a YAML block between '---' lines",
        readable,
    ),
    Rule(
        "qwen-name-present",
        Severity.HARD,
        0,
        "name is required and must not be empty",
        "Add a name that matches the skill folder",
        name_present,
    ),
    Rule(
        "qwen-name-chars",
        Severity.HARD,
        0,
        "name may contain only letters, numbers, '_', ':', '.' and '-'",
        "Remove whitespace, slashes and brackets from the name",
        name_chars,
    ),
    Rule(
        "qwen-priority",
        Severity.HARD,
        0,
        "priority must be a finite number",
        "Write priority as a number, for example 10",
        priority_number,
    ),
    Rule(
        "qwen-description-present",
        Severity.HARD,
        0,
        "description is required and must not be empty",
        "Say what the skill does and when Qwen Code should use it",
        description_present,
    ),
    Rule(
        "qwen-name-portable",
        Severity.SOFT,
        2,
        "name is not valid for the Agent Skills standard (64 characters, lowercase letters, numbers and single hyphens)",
        "Rename the skill, for example 'pdf-processing', so it installs in every tool",
        name_portable,
    ),
    Rule(
        "qwen-description-length",
        Severity.SOFT,
        2,
        "description is longer than the standard's 1,024 characters",
        "Shorten the description",
        description_length,
    ),
    Rule(
        "qwen-compatibility-length",
        Severity.SOFT,
        2,
        "compatibility is longer than the standard's 500 characters",
        "Shorten compatibility",
        compatibility_length,
    ),
    Rule(
        "qwen-allowed-tools",
        Severity.SOFT,
        1,
        "Qwen Code ignores allowed-tools written for another agent",
        "Use allowedTools for Qwen Code",
        allowed_tools_ignored,
    ),
    Rule(
        "qwen-name-slug",
        Severity.SOFT,
        2,
        "name should equal the skill folder name",
        "Rename the skill or its folder so both match",
        name_slug,
    ),
    Rule(
        "qwen-unknown-keys",
        Severity.SOFT,
        2,
        "frontmatter keys Qwen Code does not read are ignored",
        "Remove the keys or move them under metadata",
        unknown_keys,
    ),
    Rule(
        "qwen-body-length",
        Severity.SOFT,
        3,
        "SKILL.md is longer than the recommended 500 lines",
        "Move detail into reference files linked from SKILL.md",
        body_length,
    ),
)


class QwenAdapter(Adapter):
    name = "qwen"
    rules = RULES

    def render(self, package: Package) -> dict[str, bytes]:
        """Qwen reads the canonical folder as it is: SKILL.md plus its files."""
        return dict(package)

    def install_path(self, scope: Scope, slug: str, root: Path | None = None) -> Path:
        """`~/.qwen/skills/<slug>` for the user, `<root>/.qwen/skills/<slug>` for the project."""
        base = Path.home() if Scope(scope) is Scope.USER else (root or Path.cwd())

        return base / ".qwen" / "skills" / slug


QWEN = QwenAdapter()
