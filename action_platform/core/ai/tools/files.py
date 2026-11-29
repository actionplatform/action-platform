"""The checkout's files as an agent sees them: listed, read, searched, written and patched, inside the checkout only."""

from __future__ import annotations

import os
import re
from pathlib import Path

from action_platform.core.ai.tools.base import (
    Confined,
    Refused,
    Tool,
    ToolResult,
    schema,
)

SKIPPED = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "dist",
    "build",
    "target",
    ".next",
    "vendor",
}
MAX_LISTED = 500
MAX_LINES = 400
MAX_MATCHES = 200
MAX_FILE_BYTES = 1_000_000
MAX_WRITE_BYTES = 500_000


def walk(confined: Confined, start: Path) -> list[Path]:
    found: list[Path] = []

    for folder, dirs, files in os.walk(start):
        dirs[:] = sorted(d for d in dirs if d not in SKIPPED)

        for name in sorted(files):
            path = Path(folder) / name

            if not path.is_symlink() and not confined.masker.secret_file(name):
                found.append(path)

    return found


def text_of(path: Path) -> str | None:
    if path.stat().st_size > MAX_FILE_BYTES:
        return None

    data = path.read_bytes()

    if b"\0" in data[:8000]:
        return None

    return data.decode("utf-8", errors="replace")


class ListFiles(Tool):
    name = "list_files"
    description = "List the files under a folder of the checkout (dependency and build folders skipped)."
    parameters = schema(
        path={
            "type": "string",
            "description": "Folder relative to the checkout; `.` for all.",
        }
    )

    def __init__(self, confined: Confined) -> None:
        self.confined = confined

    def __call__(self, path: str = ".") -> ToolResult:
        start = self.confined.path(path)

        if not start.is_dir():
            raise Refused(f"{path} is not a folder")

        files = [self.confined.relative(p) for p in walk(self.confined, start)]
        shown = files[:MAX_LISTED]
        more = f"\n[{len(files) - MAX_LISTED} more]" if len(files) > MAX_LISTED else ""

        return ToolResult(
            True, "\n".join(shown) + more, f"{len(files)} file(s) in {path}"
        )


class ReadFile(Tool):
    name = "read_file"
    description = (
        f"Read a text file, with line numbers; at most {MAX_LINES} lines per call."
    )
    parameters = schema(
        ["path"],
        path={"type": "string"},
        start={"type": "integer", "description": "First line, from 1."},
        end={"type": "integer", "description": "Last line, inclusive."},
    )

    def __init__(self, confined: Confined) -> None:
        self.confined = confined

    def __call__(self, path: str, start: int = 1, end: int = 0) -> ToolResult:
        full = self.confined.path(path)

        if not full.is_file():
            raise Refused(f"{path} is not a file")

        text = text_of(full)

        if text is None:
            raise Refused(f"{path} is binary or larger than {MAX_FILE_BYTES} bytes")

        lines = text.splitlines()
        first = max(start, 1)
        last = min(end or first + MAX_LINES - 1, first + MAX_LINES - 1, len(lines))
        body = "\n".join(f"{n}\t{lines[n - 1]}" for n in range(first, last + 1))
        more = f"\n[{len(lines) - last} more lines]" if last < len(lines) else ""

        return ToolResult(
            True, body + more, f"{path} lines {first}-{last} of {len(lines)}"
        )


class SearchFiles(Tool):
    name = "search"
    description = "Search the text files of the checkout for a regular expression; answers path:line: text."
    parameters = schema(
        ["pattern"],
        pattern={"type": "string", "description": "Python regular expression."},
        path={
            "type": "string",
            "description": "Folder or file to search; `.` for all.",
        },
    )

    def __init__(self, confined: Confined) -> None:
        self.confined = confined

    def __call__(self, pattern: str, path: str = ".") -> ToolResult:
        try:
            expression = re.compile(pattern)
        except re.error as e:
            raise Refused(f"not a regular expression: {e}") from e

        start = self.confined.path(path)
        files = [start] if start.is_file() else walk(self.confined, start)
        hits: list[str] = []

        for file in files:
            text = text_of(file)

            if text is None:
                continue

            for number, line in enumerate(text.splitlines(), 1):
                if expression.search(line):
                    hits.append(
                        f"{self.confined.relative(file)}:{number}: {line[:300]}"
                    )

                    if len(hits) >= MAX_MATCHES:
                        return ToolResult(
                            True,
                            "\n".join(hits) + "\n[more matches cut]",
                            f"{MAX_MATCHES}+ match(es)",
                        )

        return ToolResult(True, "\n".join(hits) or "no match", f"{len(hits)} match(es)")


class WriteFile(Tool):
    name = "write_file"
    description = "Create or replace a file of the checkout with the given content."
    parameters = schema(
        ["path", "content"], path={"type": "string"}, content={"type": "string"}
    )

    def __init__(self, confined: Confined) -> None:
        self.confined = confined

    def __call__(self, path: str, content: str) -> ToolResult:
        full = self.confined.path(path, write=True)

        if len(content.encode("utf-8")) > MAX_WRITE_BYTES:
            raise Refused(f"content larger than {MAX_WRITE_BYTES} bytes")

        if full.is_dir():
            raise Refused(f"{path} is a folder")

        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_bytes(content.encode("utf-8"))

        return ToolResult(
            True, f"wrote {path} ({len(content)} characters)", f"wrote {path}"
        )


class PatchFile(Tool):
    name = "patch_file"
    description = "Replace one exact occurrence of `old` with `new` in a file; `old` must appear exactly once."
    parameters = schema(
        ["path", "old", "new"],
        path={"type": "string"},
        old={"type": "string"},
        new={"type": "string"},
    )

    def __init__(self, confined: Confined) -> None:
        self.confined = confined

    def __call__(self, path: str, old: str, new: str) -> ToolResult:
        full = self.confined.path(path, write=True)

        if not full.is_file():
            raise Refused(f"{path} is not a file")

        text = full.read_bytes().decode("utf-8")
        count = text.count(old) if old else 0

        if count != 1:
            raise Refused(f"`old` appears {count} times in {path}; it must appear once")

        full.write_bytes(text.replace(old, new, 1).encode("utf-8"))

        return ToolResult(True, f"patched {path}", f"patched {path}")


__all__ = ["ListFiles", "PatchFile", "ReadFile", "SearchFiles", "WriteFile", "walk"]
