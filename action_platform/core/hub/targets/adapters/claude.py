"""The `claude` target: Agent Skills for Claude Code, claude.ai and the Claude API (spec in docs/hub_targets/claude.md)."""

from __future__ import annotations

import re
from pathlib import Path

from action_platform.core.hub.lint.context import Context
from action_platform.core.hub.lint.models import Rule, Severity
from action_platform.core.hub.targets.models import Adapter, Package, Scope

NAME_MAX = 64
DESCRIPTION_MAX = 1024
LISTING_MAX = 1536
COMPATIBILITY_MAX = 500
BODY_LINES = 500
NAME_CHARS = re.compile(r"^[a-z0-9-]+$")
RESERVED_WORDS = ("anthropic", "claude")
RESERVED_NAMES = ("synced",)
XML_TAG = re.compile(r"</?[A-Za-z][^>]*>")
UPLOAD_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}
CLAUDE_CODE_KEYS = {
    "when_to_use",
    "argument-hint",
    "arguments",
    "disable-model-invocation",
    "user-invocable",
    "disallowed-tools",
    "model",
    "effort",
    "context",
    "agent",
    "background",
    "hooks",
    "paths",
    "shell",
}
HUB_KEYS = {"version", "targets"}
KNOWN_KEYS = UPLOAD_KEYS | CLAUDE_CODE_KEYS | HUB_KEYS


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

    if not NAME_CHARS.match(name):
        problems.append("only lowercase letters, numbers and hyphens are allowed")

    return "; ".join(problems) or None


def name_reserved(context: Context) -> str | None:
    name = text(context, "name")

    if name is None:
        return None

    words = [word for word in RESERVED_WORDS if word in name]

    if name in RESERVED_NAMES:
        words.append(name)

    return f"reserved: {', '.join(words)}" if words else None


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


def no_xml(context: Context) -> str | None:
    found = [
        key
        for key in ("name", "description")
        if XML_TAG.search(text(context, key) or "")
    ]

    return ", ".join(found) if found else None


def compatibility_length(context: Context) -> str | None:
    value = text(context, "compatibility") or ""

    if len(value) > COMPATIBILITY_MAX:
        return f"{len(value)} characters, the limit is {COMPATIBILITY_MAX}"

    return None


def listing_length(context: Context) -> str | None:
    total = len(text(context, "description") or "") + len(
        text(context, "when_to_use") or ""
    )

    if total > LISTING_MAX:
        return f"{total} characters, the listing keeps {LISTING_MAX}"

    return None


def unknown_keys(context: Context) -> str | None:
    unknown = sorted(set(context.manifest or {}) - KNOWN_KEYS)

    return ", ".join(unknown) if unknown else None


def upload_keys(context: Context) -> str | None:
    extra = sorted(set(context.manifest or {}) & (CLAUDE_CODE_KEYS | HUB_KEYS))

    return ", ".join(extra) if extra else None


def body_length(context: Context) -> str | None:
    lines = len(context.body.splitlines())

    if lines > BODY_LINES:
        return f"{lines} lines, the guidance is {BODY_LINES}"

    return None


RULES = (
    Rule(
        "claude-skill-md",
        Severity.HARD,
        0,
        "SKILL.md is required at the root of the skill folder",
        "Put SKILL.md in the root of the package",
        skill_md,
    ),
    Rule(
        "claude-frontmatter",
        Severity.HARD,
        0,
        "SKILL.md frontmatter cannot be read",
        "Start SKILL.md with a YAML block between '---' lines",
        readable,
    ),
    Rule(
        "claude-name-shape",
        Severity.HARD,
        0,
        "name must be at most 64 characters of lowercase letters, numbers and hyphens",
        "Rename the skill, for example 'pdf-processing'",
        name_shape,
    ),
    Rule(
        "claude-name-reserved",
        Severity.HARD,
        0,
        "name uses a reserved word",
        "Drop 'anthropic', 'claude' and 'synced' from the name",
        name_reserved,
    ),
    Rule(
        "claude-description-present",
        Severity.HARD,
        0,
        "description is required and must not be empty",
        "Say what the skill does and when Claude should use it",
        description_present,
    ),
    Rule(
        "claude-description-length",
        Severity.HARD,
        0,
        "description is longer than 1,024 characters",
        "Shorten the description",
        description_length,
    ),
    Rule(
        "claude-no-xml",
        Severity.HARD,
        0,
        "name and description cannot contain XML tags",
        "Remove the tags",
        no_xml,
    ),
    Rule(
        "claude-compatibility-length",
        Severity.HARD,
        0,
        "compatibility is longer than 500 characters",
        "Shorten compatibility",
        compatibility_length,
    ),
    Rule(
        "claude-listing-length",
        Severity.SOFT,
        3,
        "description and when_to_use are cut at 1,536 characters in the skill listing",
        "Keep the key use case in the first lines",
        listing_length,
    ),
    Rule(
        "claude-unknown-keys",
        Severity.SOFT,
        2,
        "frontmatter keys Claude does not know are ignored",
        "Remove the keys or move them under metadata",
        unknown_keys,
    ),
    Rule(
        "claude-upload-keys",
        Severity.SOFT,
        2,
        "claude.ai and the Skills API reject these keys on upload",
        "Keep only name, description, license, compatibility, metadata and allowed-tools when the skill is uploaded there",
        upload_keys,
    ),
    Rule(
        "claude-body-length",
        Severity.SOFT,
        3,
        "SKILL.md is longer than the recommended 500 lines",
        "Move detail into reference files linked from SKILL.md",
        body_length,
    ),
)


class ClaudeAdapter(Adapter):
    name = "claude"
    rules = RULES

    def render(self, package: Package) -> dict[str, bytes]:
        """Claude reads the canonical folder as it is: SKILL.md plus its files."""
        return dict(package)

    def install_path(self, scope: Scope, slug: str, root: Path | None = None) -> Path:
        """`~/.claude/skills/<slug>` for the user, `<root>/.claude/skills/<slug>` for the project."""
        base = Path.home() if Scope(scope) is Scope.USER else (root or Path.cwd())

        return base / ".claude" / "skills" / slug


CLAUDE = ClaudeAdapter()
