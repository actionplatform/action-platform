"""The `chatgpt` target: an export for ChatGPT Skills and custom instructions (spec in docs/hub_targets/chatgpt.md)."""

from __future__ import annotations

import re
from pathlib import Path

from action_platform.core.exception import ActionPlatformError
from action_platform.core.hub.lint.context import Context
from action_platform.core.hub.lint.models import Rule, Severity
from action_platform.core.hub.targets.models import Adapter, Package, Scope

NAME_MAX = 64
DESCRIPTION_MAX = 1024
COMPATIBILITY_MAX = 500
BODY_LINES = 500
INSTRUCTIONS_MAX = 5000
INSTRUCTIONS_FREE_MAX = 1500
SKILL_DIR = "skill/"
INSTRUCTIONS_FILE = "custom-instructions.txt"
NAME_SHAPE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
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


def name_shape(context: Context) -> str | None:
    name = text(context, "name")

    if name is None:
        return None

    problems = []

    if len(name) > NAME_MAX:
        problems.append(f"{len(name)} characters, the limit is {NAME_MAX}")

    if not NAME_SHAPE.match(name):
        problems.append(
            "only lowercase letters, numbers and single hyphens inside the name are allowed"
        )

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


def instructions(context: Context) -> str:
    description = (text(context, "description") or "").strip()

    return f"{description}\n\n{context.body.strip()}".strip()


def instructions_length(context: Context) -> str | None:
    size = len(instructions(context))

    if size > INSTRUCTIONS_MAX:
        return f"{size} characters, the limit is {INSTRUCTIONS_MAX}"

    return None


def instructions_free_length(context: Context) -> str | None:
    size = len(instructions(context))

    if size > INSTRUCTIONS_FREE_MAX:
        return f"{size} characters, the Free and Go limit is {INSTRUCTIONS_FREE_MAX}"

    return None


def body_length(context: Context) -> str | None:
    lines = len(context.body.splitlines())

    if lines > BODY_LINES:
        return f"{lines} lines, the guidance is {BODY_LINES}"

    return None


RULES = (
    Rule(
        "chatgpt-skill-md",
        Severity.HARD,
        0,
        "SKILL.md is required at the root of the skill folder",
        "Put SKILL.md in the root of the package",
        skill_md,
    ),
    Rule(
        "chatgpt-frontmatter",
        Severity.HARD,
        0,
        "SKILL.md frontmatter cannot be read",
        "Start SKILL.md with a YAML block between '---' lines",
        readable,
    ),
    Rule(
        "chatgpt-name-shape",
        Severity.HARD,
        0,
        "name must be at most 64 characters of lowercase letters, numbers and single hyphens",
        "Rename the skill, for example 'pdf-processing'",
        name_shape,
    ),
    Rule(
        "chatgpt-description-present",
        Severity.HARD,
        0,
        "description is required and must not be empty",
        "Say what the skill does and when ChatGPT should use it",
        description_present,
    ),
    Rule(
        "chatgpt-description-length",
        Severity.HARD,
        0,
        "description is longer than 1,024 characters",
        "Shorten the description",
        description_length,
    ),
    Rule(
        "chatgpt-compatibility-length",
        Severity.HARD,
        0,
        "compatibility is longer than 500 characters",
        "Shorten compatibility",
        compatibility_length,
    ),
    Rule(
        "chatgpt-name-slug",
        Severity.SOFT,
        2,
        "name should equal the skill folder name",
        "Rename the skill or its folder so both match",
        name_slug,
    ),
    Rule(
        "chatgpt-unknown-keys",
        Severity.SOFT,
        2,
        "frontmatter keys ChatGPT does not read are ignored",
        "Remove the keys or move them under metadata",
        unknown_keys,
    ),
    Rule(
        "chatgpt-instructions-length",
        Severity.SOFT,
        2,
        "the custom instructions export is longer than the 5,000 characters ChatGPT saves on paid plans",
        "Shorten the description and body, or upload the skill folder instead",
        instructions_length,
    ),
    Rule(
        "chatgpt-instructions-free-length",
        Severity.SOFT,
        1,
        "the custom instructions export is longer than the 1,500 characters ChatGPT saves on Free and Go plans",
        "Shorten the description and body for Free and Go users",
        instructions_free_length,
    ),
    Rule(
        "chatgpt-body-length",
        Severity.SOFT,
        3,
        "SKILL.md is longer than the recommended 500 lines",
        "Move detail into reference files linked from SKILL.md",
        body_length,
    ),
)


class ChatGPTAdapter(Adapter):
    name = "chatgpt"
    rules = RULES

    def render(self, package: Package) -> dict[str, bytes]:
        """The skill folder under `skill/` to upload, and `custom-instructions.txt` to paste."""
        context = Context.build("skill", package)
        files = {f"{SKILL_DIR}{path}": content for path, content in package.items()}
        files[INSTRUCTIONS_FILE] = f"{instructions(context)}\n".encode()

        return files

    def install_path(self, scope: Scope, slug: str, root: Path | None = None) -> Path:
        """ChatGPT has no on-disk install: the destination is a setting in the app."""
        raise ActionPlatformError(
            "The chatgpt target has no on-disk install; use `hub export --target chatgpt`"
        )


CHATGPT = ChatGPTAdapter()
