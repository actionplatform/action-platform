"""Which language a repository is written in."""

from __future__ import annotations

from pathlib import Path

MARKERS = [
    ("pyproject.toml", "python"),
    ("go.mod", "go"),
    ("composer.json", "php"),
    ("mix.exs", "elixir"),
    ("Package.swift", "swift"),
    ("build.sbt", "scala"),
    ("*.sln", "csharp"),
    ("*.slnx", "csharp"),
    ("*.csproj", "csharp"),
    ("package.json", "node"),
    ("pom.xml", "java"),
    ("Cargo.toml", "rust"),
    ("Gemfile", "ruby"),
    ("requirements.txt", "python"),
    ("setup.py", "python"),
    ("Pipfile", "python"),
    ("build.gradle", "java"),
    ("build.gradle.kts", "java"),
    ("settings.gradle.kts", "java"),
    ("tsconfig.json", "node"),
]

EXTENSIONS = {
    ".py": "python",
    ".go": "go",
    ".ts": "node",
    ".tsx": "node",
    ".js": "node",
    ".jsx": "node",
    ".php": "php",
    ".java": "java",
    ".kt": "kotlin",
    ".rs": "rust",
    ".rb": "ruby",
    ".cs": "csharp",
    ".ex": "elixir",
    ".exs": "elixir",
    ".swift": "swift",
    ".scala": "scala",
    ".sc": "scala",
}

KOTLIN_DIRS = ("src/main/kotlin", "src/test/kotlin")

KOTLIN_BUILD_FILES = ("pom.xml", "build.gradle", "build.gradle.kts")

KOTLIN_PLUGINS = ("kotlin(", "org.jetbrains.kotlin", "kotlin-maven-plugin")

SKIP_DIRS = {
    ".git",
    "node_modules",
    "vendor",
    "dist",
    "build",
    ".venv",
    "venv",
    "target",
}


class LanguageDetector:
    """By manifest file first (pyproject.toml, go.mod, composer.json…), then by the most common source extension.

    A package.json does not outweigh sources: another language's manifest comes before it,
    and without one, a language with more source files than node wins over it.
    """

    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def by_marker(self) -> str:
        for marker, language in MARKERS:
            if any(self.root.glob(marker)):
                return (
                    "kotlin" if language == "java" and self.has_kotlin() else language
                )

        return ""

    def has_kotlin(self) -> bool:
        for directory in KOTLIN_DIRS:
            if any(self.root.glob(directory)) or any(self.root.glob(f"*/{directory}")):
                return True

        if self.extension_counts().get("kotlin"):
            return True

        for name in KOTLIN_BUILD_FILES:
            for path in (self.root / name, *self.root.glob(f"*/{name}")):
                try:
                    text = path.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue

                if any(plugin in text for plugin in KOTLIN_PLUGINS):
                    return True

        return False

    def by_extension(self) -> str:
        counts = self.extension_counts()

        return max(counts, key=counts.__getitem__) if counts else ""

    def extension_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}

        for path in self.root.rglob("*"):
            if any(part in SKIP_DIRS for part in path.parts):
                continue

            language = EXTENSIONS.get(path.suffix)

            if language and path.is_file():
                counts[language] = counts.get(language, 0) + 1

        return counts

    def detect(self) -> str:
        language = self.by_marker()

        if language != "node":
            return language or self.by_extension()

        counts = self.extension_counts()
        top = max(counts, key=counts.__getitem__, default="node")

        return top if counts.get(top, 0) > counts.get("node", 0) else "node"


def detect_language(root: Path) -> str:
    return LanguageDetector(root).detect()


WORDPRESS_HEADERS = ("Plugin Name:", "Theme Name:")

WORDPRESS_PACKAGE_TYPES = ("wordpress-plugin", "wordpress-theme", "wordpress-muplugin")


def is_wordpress(root: Path) -> bool:
    root = Path(root)

    for path in (*root.glob("*.php"), root / "style.css"):
        try:
            head = path.read_text(encoding="utf-8", errors="ignore")[:8192]
        except OSError:
            continue

        if any(header in head for header in WORDPRESS_HEADERS):
            return True

    try:
        composer = (root / "composer.json").read_text(encoding="utf-8")
    except OSError:
        return False

    return any(f'"{kind}"' in composer for kind in WORDPRESS_PACKAGE_TYPES)


def detect_stack(root: Path, language: str) -> str:
    return "wordpress" if language == "php" and is_wordpress(root) else ""
