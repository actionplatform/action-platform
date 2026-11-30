"""The language runtime an app runs on: `[project] runtime` in platform.toml, the version the repository declares, the runtimes a deploy target accepts, and whether the three agree."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Literal, Protocol

import tomllib

from action_platform.core.context import Check

Version = tuple[int, ...]
Status = Literal["unset", "ok", "unsupported", "mismatch", "deprecating"]

WARN_BEFORE = timedelta(days=180)
LOWEST = re.compile(r"^\s*(?:>=|>|~>|~=|\^|~|==|=)?\s*v?(\d+(?:\.\d+)?)")
NUMBER = re.compile(r"(\d+)(?:\.(\d+))?")
GEMFILE_RUBY = re.compile(r"^\s*ruby\s+[\"']([^\"']+)[\"']", re.MULTILINE)
POM_JAVA = re.compile(
    r"<(?:maven\.compiler\.release|java\.version|maven\.compiler\.target)>\s*([\d.]+)\s*<"
)
GRADLE_JAVA = re.compile(r"(?:JavaLanguageVersion\.of|jvmToolchain)\(\s*(\d+)\s*\)")
TARGET_FRAMEWORK = re.compile(r"<TargetFramework>\s*net(\d+\.\d+)")


class Files(Protocol):
    def read_text(self, path: str) -> str | None: ...


@dataclass(frozen=True)
class RuntimeVersion:
    """One runtime a deploy target runs: its identifier (`python3.12`, `nodejs22.x`), the language, a label and, when it has one, the day it is deprecated."""

    id: str
    language: str
    label: str
    deprecates: date | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "language": self.language,
            "label": self.label,
            "deprecates": self.deprecates.isoformat() if self.deprecates else None,
        }


@dataclass(frozen=True)
class Language:
    name: str
    label: str
    parts: int
    declared: Callable[[Files], str | None]
    files: str


@dataclass(frozen=True)
class RuntimeStatus:
    """What the app's runtime is against what the repository declares and the target accepts; `supported` None when the target runs any."""

    language: str
    configured: str | None
    declared: str | None
    supported: list[RuntimeVersion] | None
    checks: list[Check] = field(default_factory=list)

    @property
    def status(self) -> Status:
        if not self.configured:
            return "unset"

        failed = {c.id for c in self.checks if not c.ok}

        if "runtime.supported" in failed:
            return "unsupported"

        if "runtime.declared" in failed:
            return "mismatch"

        if "runtime.deprecation" in failed:
            return "deprecating"

        return "ok"


def lowest(text: str | None) -> str | None:
    """The lowest version a constraint like `>= 3.14`, `^3.14`, `v26` or `3.14.1` allows, or None for one with no floor."""
    found = LOWEST.match(text or "")

    return found.group(1) if found else None


def version(text: str, parts: int) -> Version | None:
    """The first `parts` numbers of `text` (`python3.12` → (3, 12), `nodejs22.x` → (22,))."""
    found = NUMBER.search(text)

    if found is None:
        return None

    numbers = (int(found.group(1)), int(found.group(2) or 0))

    return numbers[:parts]


def first_line(files: Files, path: str) -> str | None:
    """The version on the first line of a version file such as `.nvmrc` or `.ruby-version`."""
    lines = (files.read_text(path) or "").strip().splitlines()
    found = NUMBER.search(lines[0]) if lines else None

    return found.group(0) if found else None


def parsed(files: Files, path: str) -> dict[str, Any]:
    text = files.read_text(path)

    if text is None:
        return {}

    try:
        found = json.loads(text) if path.endswith(".json") else tomllib.loads(text)
    except (json.JSONDecodeError, tomllib.TOMLDecodeError):
        return {}

    return found if isinstance(found, dict) else {}


def dig(data: dict[str, Any], *keys: str) -> str | None:
    value: Any = data

    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None

    return value if isinstance(value, str) else None


def searched(files: Files, pattern: re.Pattern[str], *paths: str) -> str | None:
    for path in paths:
        found = pattern.search(files.read_text(path) or "")

        if found:
            return found.group(1)

    return None


def python_version(files: Files) -> str | None:
    pyproject = parsed(files, "pyproject.toml")

    return (
        first_line(files, ".python-version")
        or lowest(dig(pyproject, "project", "requires-python"))
        or lowest(dig(pyproject, "tool", "poetry", "dependencies", "python"))
    )


def node_version(files: Files) -> str | None:
    return first_line(files, ".nvmrc") or lowest(
        dig(parsed(files, "package.json"), "engines", "node")
    )


def java_version(files: Files) -> str | None:
    return (
        first_line(files, ".java-version")
        or searched(files, POM_JAVA, "pom.xml")
        or searched(files, GRADLE_JAVA, "build.gradle.kts", "build.gradle")
    )


def dotnet_version(files: Files) -> str | None:
    return lowest(dig(parsed(files, "global.json"), "sdk", "version")) or searched(
        files, TARGET_FRAMEWORK, "Directory.Build.props"
    )


def ruby_version(files: Files) -> str | None:
    gemfile = searched(files, GEMFILE_RUBY, "Gemfile")

    return lowest(gemfile) if gemfile else first_line(files, ".ruby-version")


JAVA = Language(
    "java",
    "Java",
    1,
    java_version,
    ".java-version and the pom or Gradle toolchain",
)
LANGUAGES = {
    language.name: language
    for language in (
        Language(
            "python",
            "Python",
            2,
            python_version,
            ".python-version and requires-python",
        ),
        Language("node", "Node", 1, node_version, ".nvmrc and engines.node"),
        JAVA,
        Language("kotlin", "Java", 1, java_version, JAVA.files),
        Language(
            "csharp", ".NET", 2, dotnet_version, "global.json and TargetFramework"
        ),
        Language(
            "ruby",
            "Ruby",
            2,
            ruby_version,
            "the Gemfile's `ruby` line and .ruby-version",
        ),
    )
}


def declared(files: Files, language: str) -> str | None:
    """The `language` version the repository declares, or None when it declares none or the language has no reader."""
    found = LANGUAGES.get(language)

    return found.declared(files) if found else None


def configured(manifest: dict[str, Any]) -> str | None:
    """`[project] runtime` of a parsed platform.toml, or None."""
    project = manifest.get("project")
    value = project.get("runtime") if isinstance(project, dict) else None

    return value if isinstance(value, str) and value else None


def supported_check(
    runtime: str, supported: list[RuntimeVersion], target: str
) -> Check:
    if any(row.id == runtime for row in supported):
        return Check("runtime.supported", True, f"{target} runs {runtime}")

    ids = ", ".join(row.id for row in supported) or "none for this language"

    return Check(
        "runtime.supported",
        False,
        f"{target} does not run {runtime}; it runs {ids}",
        fix="set [project] runtime in platform.toml to one of them",
    )


def declared_check(runtime: str, language: Language, found: str) -> Check:
    have = version(runtime, language.parts)
    wanted = version(found, language.parts)

    if have is None or wanted is None or wanted <= have:
        return Check(
            "runtime.declared",
            True,
            f"{runtime} runs the {language.label} {found} the repository declares",
        )

    return Check(
        "runtime.declared",
        False,
        f"the repository declares {language.label} {found}, but platform.toml runs {runtime}",
        fix=f"raise [project] runtime, or lower {language.files}",
    )


def deprecation_check(row: RuntimeVersion, today: date) -> Check:
    if row.deprecates is None or today + WARN_BEFORE < row.deprecates:
        return Check(
            "runtime.deprecation", True, f"{row.id} is not close to deprecation"
        )

    when = "was" if today >= row.deprecates else "is"

    return Check(
        "runtime.deprecation",
        False,
        f"{row.id} {when} deprecated on {row.deprecates.isoformat()}",
        severity="warning",
        fix="move [project] runtime to a newer version",
    )


def runtime_status(
    language: str,
    runtime: str | None,
    files: Files,
    supported: list[RuntimeVersion] | None,
    target: str,
    today: date | None = None,
) -> RuntimeStatus:
    """The app's runtime against `files` (what the repository declares) and `supported` (the target's runtimes, None for any): a Check per rule — in the target's list, at or above the declared version, not close to deprecation."""
    found = declared(files, language)
    status = RuntimeStatus(language, runtime, found, supported)

    if not runtime:
        return status

    checks: list[Check] = []

    if supported is not None:
        checks.append(supported_check(runtime, supported, target))

    known = LANGUAGES.get(language)

    if known is not None and found:
        checks.append(declared_check(runtime, known, found))

    row = next((r for r in supported or [] if r.id == runtime), None)

    if row is not None:
        checks.append(deprecation_check(row, today or date.today()))

    for check in checks:
        check.target = target

    return RuntimeStatus(language, runtime, found, supported, checks)


__all__ = [
    "LANGUAGES",
    "Files",
    "Language",
    "RuntimeStatus",
    "RuntimeVersion",
    "configured",
    "declared",
    "lowest",
    "runtime_status",
    "version",
]
