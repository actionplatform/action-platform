"""Skill rules: SKILL.md with frontmatter, a useful body, files that exist and are linked."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from action_platform.core.hub.lint.context import Context
from action_platform.core.hub.lint.models import Rule, Severity
from action_platform.core.hub.lint.rules.common import COMMON
from action_platform.core.release.versioning import Version

ALLOWED_KEYS = {
    "name",
    "description",
    "version",
    "license",
    "allowed-tools",
    "compatibility",
    "targets",
    "metadata",
}
KEBAB = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TRIGGER = re.compile(r"\b(use when|use this when|use it when|read before)\b", re.I)
PLACEHOLDER = re.compile(
    r"\b(?:TODO|FIXME|TBD|XXX)\b|lorem ipsum|\[(?:insert|your)[^\]]*\]|<(?:placeholder|your[\w -]*)>",
    re.I,
)
WHEN = re.compile(r"^#{1,6}\s+.*\b(when to use|usage|use cases?)\b", re.I | re.M)
STEPS = re.compile(
    r"^#{1,6}\s+.*\b(steps?|workflow|process|procedure|instructions?)\b", re.I | re.M
)
HEADING = re.compile(r"^(#{1,6})\s+\S", re.M)
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
TICKED = re.compile(r"`([\w./-]+/[\w.-]+\.[A-Za-z0-9]+)`")
SKIPPED = ("http://", "https://", "mailto:", "#")

DESCRIPTION_MIN = 30
DESCRIPTION_MAX = 1024
BODY_MIN = 200
BODY_MAX = 20000
MAX_FILES = 50
MAX_FILE_BYTES = 256 * 1024
MAX_TOTAL_BYTES = 1024 * 1024
ROOT_FILES = {"SKILL.md", "CHANGELOG.md", "README.md", "LICENSE", "LICENSE.md"}
IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp"}


def meta(context: Context) -> dict:
    return context.manifest or {}


def description(context: Context) -> str:
    value = meta(context).get("description")

    return value.strip() if isinstance(value, str) else ""


def manifest_present(context: Context) -> str | None:
    return context.manifest_error if context.manifest is None else None


def schema(context: Context) -> str | None:
    if context.manifest is None:
        return None

    problems = []
    unknown = sorted(set(context.manifest) - ALLOWED_KEYS)

    if unknown:
        problems.append(f"keys not allowed: {', '.join(unknown)}")

    for key in ("name", "description"):
        if not isinstance(context.manifest.get(key), str) or not context.manifest[key]:
            problems.append(f"{key} must be a non-empty string")

    return "; ".join(problems) or None


def name_valid(context: Context) -> str | None:
    name = meta(context).get("name")

    if context.manifest is None or not isinstance(name, str):
        return None

    if not KEBAB.match(name):
        return f"{name!r} is not kebab-case"

    if context.slug is not None and name != context.slug:
        return f"{name!r} differs from the slug {context.slug!r}"

    return None


def version_semver(context: Context) -> str | None:
    version = meta(context).get("version")

    if version is None:
        return None

    if not isinstance(version, str) or not Version.is_valid(version):
        return f"{version!r} is not semver"

    return None


def description_length(context: Context) -> str | None:
    size = len(description(context))

    if DESCRIPTION_MIN <= size <= DESCRIPTION_MAX:
        return None

    return f"{size} characters, expected {DESCRIPTION_MIN} to {DESCRIPTION_MAX}"


def description_trigger(context: Context) -> str | None:
    return None if TRIGGER.search(description(context)) else "no usage trigger"


def body_min(context: Context) -> str | None:
    size = len(context.body.strip())

    return None if size >= BODY_MIN else f"{size} characters, expected {BODY_MIN}+"


def body_max(context: Context) -> str | None:
    size = len(context.body)

    return (
        None if size <= BODY_MAX else f"{size} characters, expected {BODY_MAX} or less"
    )


def no_placeholder(context: Context) -> str | None:
    found = PLACEHOLDER.search(context.body) or PLACEHOLDER.search(description(context))

    return found.group(0) if found else None


def sections(context: Context) -> str | None:
    missing = []

    if not WHEN.search(context.body):
        missing.append("when to use")

    if not STEPS.search(context.body):
        missing.append("steps")

    return f"missing: {', '.join(missing)}" if missing else None


def headings_order(context: Context) -> str | None:
    previous = 0

    for match in HEADING.finditer(context.body):
        level = len(match.group(1))

        if previous and level > previous + 1:
            return f"h{previous} followed by h{level}"

        previous = level

    return None


def resolve(base: str, target: str) -> str:
    cleaned = target.split("#", 1)[0].split("?", 1)[0]

    return PurePosixPath(base, cleaned).as_posix() if base else cleaned


def references(context: Context, path: str) -> set[str]:
    text = context.text(path)
    base = str(PurePosixPath(path).parent) if "/" in path else ""
    found = set()

    for target in LINK.findall(text):
        if target.startswith(SKIPPED):
            continue

        found.add(normalize(resolve(base, target)))

    for target in TICKED.findall(text):
        found.add(normalize(target))

    return found


def normalize(path: str) -> str:
    parts: list[str] = []

    for part in PurePosixPath(path).parts:
        if part == "..":
            if parts:
                parts.pop()
        elif part != ".":
            parts.append(part)

    return "/".join(parts)


def texts(context: Context) -> list[str]:
    return [path for path in context.paths if not binary(context, path)]


def references_exist(context: Context) -> str | None:
    if not context.has("SKILL.md"):
        return None

    missing = set()

    for path in texts(context):
        if not path.endswith((".md", ".txt")):
            continue

        for target in references(context, path):
            if target and not context.has(target):
                missing.add(target)

    return ", ".join(sorted(missing)[:5]) if missing else None


def no_orphans(context: Context) -> str | None:
    if not context.has("SKILL.md"):
        return None

    reached = {"SKILL.md"}
    queue = ["SKILL.md"]

    while queue:
        current = queue.pop()

        if binary(context, current):
            continue

        for target in references(context, current):
            if context.has(target) and target not in reached:
                reached.add(target)
                queue.append(target)

    orphans = [
        path for path in context.paths if path not in reached and path not in ROOT_FILES
    ]

    return ", ".join(orphans[:5]) if orphans else None


def file_count(context: Context) -> str | None:
    count = len(context.package)

    return (
        None if count <= MAX_FILES else f"{count} files, expected {MAX_FILES} or less"
    )


def file_size(context: Context) -> str | None:
    largest = max((len(content) for content in context.package.values()), default=0)

    if largest > MAX_FILE_BYTES:
        return f"a file has {largest} bytes, expected {MAX_FILE_BYTES} or less"

    if context.total_size > MAX_TOTAL_BYTES:
        return f"{context.total_size} bytes, expected {MAX_TOTAL_BYTES} or less"

    return None


def binary(context: Context, path: str) -> bool:
    return b"\x00" in context.package[path]


def no_binaries(context: Context) -> str | None:
    found = [
        path
        for path in context.paths
        if binary(context, path) and PurePosixPath(path).suffix.lower() not in IMAGES
    ]

    return ", ".join(found[:5]) if found else None


def changelog(context: Context) -> str | None:
    if context.has("CHANGELOG.md") and context.text("CHANGELOG.md").strip():
        return None

    return "CHANGELOG.md is missing or empty"


def version_present(context: Context) -> str | None:
    return None if meta(context).get("version") else "no version in the frontmatter"


def version_bump(context: Context) -> str | None:
    version = meta(context).get("version")

    if not isinstance(version, str) or not Version.is_valid(version):
        return "no valid version to compare"

    if context.previous is None or not Version.is_valid(context.previous):
        return None

    if Version.parse(version) > Version.parse(context.previous):
        return None

    return f"{version} is not greater than {context.previous}"


RULES = (
    *COMMON,
    Rule(
        "skill-md-missing",
        Severity.HARD,
        0,
        "SKILL.md is missing or its frontmatter is invalid",
        "Add SKILL.md at the package root starting with a '---' frontmatter block",
        manifest_present,
    ),
    Rule(
        "manifest-schema",
        Severity.HARD,
        0,
        "The frontmatter is outside the schema",
        "Keep only the allowed keys: " + ", ".join(sorted(ALLOWED_KEYS)),
        schema,
    ),
    Rule(
        "name-invalid",
        Severity.HARD,
        0,
        "name must be kebab-case and equal to the slug",
        "Set name to the item's slug, lowercase words joined by hyphens",
        name_valid,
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
        "description-length",
        Severity.SOFT,
        10,
        "description must have 30 to 1024 characters",
        "Say what the skill does and when it applies in one or two sentences",
        description_length,
    ),
    Rule(
        "description-trigger",
        Severity.SOFT,
        10,
        "description has no usage trigger",
        "Include a phrase such as 'Use when ...' so agents know when to load it",
        description_trigger,
    ),
    Rule(
        "body-min-size",
        Severity.SOFT,
        5,
        "The body is too short",
        "Explain the skill in at least 200 characters",
        body_min,
    ),
    Rule(
        "body-max-size",
        Severity.SOFT,
        5,
        "The body is too long",
        "Move detail into files under references/ and link them",
        body_max,
    ),
    Rule(
        "no-placeholder",
        Severity.SOFT,
        10,
        "The skill has TODO or placeholder text",
        "Replace every TODO, TBD or placeholder with real content",
        no_placeholder,
    ),
    Rule(
        "sections",
        Severity.SOFT,
        10,
        "Expected sections are missing",
        "Add a 'When to use' section and a 'Steps' section",
        sections,
    ),
    Rule(
        "headings-order",
        Severity.SOFT,
        5,
        "Headings skip a level",
        "Nest headings one level at a time",
        headings_order,
    ),
    Rule(
        "references-exist",
        Severity.SOFT,
        10,
        "A referenced file or relative link does not exist",
        "Add the file to the package or fix the link",
        references_exist,
    ),
    Rule(
        "no-orphans",
        Severity.SOFT,
        8,
        "Files are not referenced from SKILL.md",
        "Link every file from SKILL.md or remove it",
        no_orphans,
    ),
    Rule(
        "file-count",
        Severity.SOFT,
        5,
        "The package has too many files",
        "Keep the package to 50 files or fewer",
        file_count,
    ),
    Rule(
        "file-size",
        Severity.SOFT,
        5,
        "A file or the package is too large",
        "Keep each file under 256 KiB and the package under 1 MiB",
        file_size,
    ),
    Rule(
        "no-binaries",
        Severity.SOFT,
        5,
        "The package has unexpected binary files",
        "Ship text files only; images are the one exception",
        no_binaries,
    ),
    Rule(
        "changelog",
        Severity.SOFT,
        6,
        "CHANGELOG.md is missing",
        "Add a CHANGELOG.md describing this version",
        changelog,
    ),
    Rule(
        "version-present",
        Severity.SOFT,
        3,
        "The frontmatter has no version",
        "Add version: MAJOR.MINOR.PATCH to the frontmatter",
        version_present,
    ),
    Rule(
        "version-bump",
        Severity.SOFT,
        3,
        "version is not greater than the previous one",
        "Raise the version above the last published one",
        version_bump,
    ),
)
