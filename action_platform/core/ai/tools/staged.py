"""The files of a repository read through a RepoView, with no checkout and no command: an agent lists, reads, searches and writes them, and every write stays in memory until the platform commits it."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path, PurePosixPath

from action_platform.abc.repo_view import RepoView
from action_platform.core.ai.masking import SecretMasker
from action_platform.core.ai.tools.base import (
    NEVER_WRITTEN,
    Refused,
    Tool,
    ToolResult,
    Toolset,
    schema,
)
from action_platform.core.ai.tools.files import (
    MAX_FILE_BYTES,
    MAX_LINES,
    MAX_LISTED,
    MAX_MATCHES,
    MAX_WRITE_BYTES,
    SKIPPED,
)
from action_platform.core.ai.tools.finish import Finish

Tree = Callable[[], list[str] | None]


class StagedFiles:
    """`view` as the agent sees it: `tree` names every file when the host can answer it in one request; writes land in `changes`, never on the host."""

    def __init__(
        self,
        view: RepoView,
        tree: Tree | None = None,
        masker: SecretMasker | None = None,
    ) -> None:
        self.view = view
        self.tree = tree
        self.masker = masker or SecretMasker()
        self.changes: dict[str, str] = {}
        self._paths: list[str] | None = None

    def path(self, name: str, write: bool = False) -> str:
        text = (name or ".").strip()
        pure = PurePosixPath(text)

        if pure.is_absolute() or text.startswith("~") or "\\" in text or "\0" in text:
            raise Refused(f"{name} is not a path relative to the repository")

        if ".." in pure.parts:
            raise Refused(f"{name} leaves the repository")

        found = "/".join(p for p in pure.parts if p not in ("", "."))
        parts = found.split("/") if found else []

        if parts and parts[0] in NEVER_WRITTEN:
            raise Refused(f"{name} is inside .git")

        if parts and self.masker.secret_file(parts[-1]):
            raise Refused(f"{name} may hold secrets and is not opened")

        if write and not found:
            raise Refused("the repository itself is not a file")

        return found

    def paths(self) -> list[str]:
        """Every file at the ref plus the ones written, dependency and build folders and secret files left out."""
        if self._paths is None:
            listed = self.tree() if self.tree is not None else None

            if listed is None:
                root = self.view.materialize()
                listed = [
                    p.relative_to(root).as_posix()
                    for p in root.rglob("*")
                    if p.is_file() and not p.is_symlink()
                ]

            self._paths = sorted(p for p in listed if self._shown(p))

        return sorted(set(self._paths) | set(self.changes))

    def _shown(self, path: str) -> bool:
        parts = path.split("/")

        return not any(p in SKIPPED for p in parts[:-1]) and not (
            self.masker.secret_file(parts[-1])
        )

    def is_dir(self, path: str) -> bool:
        return not path or any(p.startswith(path + "/") for p in self.paths())

    def read(self, path: str) -> str | None:
        if path in self.changes:
            return self.changes[path]

        text = self.view.read_text(path)

        if text is None or len(text.encode("utf-8", "replace")) > MAX_FILE_BYTES:
            return None

        return None if "\0" in text[:8000] else text

    def write(self, path: str, text: str) -> None:
        self.changes[path] = text

    def added(self) -> frozenset[str]:
        """The written files the ref does not have."""
        return frozenset(p for p in self.changes if not self.view.exists(p))

    def changed(self) -> dict[str, str]:
        """The writes that differ from the ref."""
        return {p: t for p, t in self.changes.items() if self.view.read_text(p) != t}

    def search_root(self) -> Path:
        return self.view.materialize()


class ListStaged(Tool):
    name = "list_files"
    description = "List the files under a folder of the repository (dependency and build folders skipped)."
    parameters = schema(
        path={
            "type": "string",
            "description": "Folder relative to the repository root; `.` for all.",
        }
    )

    def __init__(self, files: StagedFiles) -> None:
        self.files = files

    def __call__(self, path: str = ".") -> ToolResult:
        folder = self.files.path(path)

        if not self.files.is_dir(folder):
            raise Refused(f"{path} is not a folder")

        prefix = folder + "/" if folder else ""
        found = [p for p in self.files.paths() if p.startswith(prefix)]
        shown = found[:MAX_LISTED]
        more = f"\n[{len(found) - MAX_LISTED} more]" if len(found) > MAX_LISTED else ""

        return ToolResult(
            True, "\n".join(shown) + more, f"{len(found)} file(s) in {path}"
        )


class ReadStaged(Tool):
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

    def __init__(self, files: StagedFiles) -> None:
        self.files = files

    def __call__(self, path: str, start: int = 1, end: int = 0) -> ToolResult:
        found = self.files.path(path)
        text = self.files.read(found) if found else None

        if text is None:
            raise Refused(
                f"{path} is not a text file of the repository (missing, binary or larger than {MAX_FILE_BYTES} bytes)"
            )

        lines = text.splitlines()
        first = max(start, 1)
        last = min(end or first + MAX_LINES - 1, first + MAX_LINES - 1, len(lines))
        body = "\n".join(f"{n}\t{lines[n - 1]}" for n in range(first, last + 1))
        more = f"\n[{len(lines) - last} more lines]" if last < len(lines) else ""

        return ToolResult(
            True, body + more, f"{path} lines {first}-{last} of {len(lines)}"
        )


class SearchStaged(Tool):
    name = "search"
    description = "Search the text files of the repository for a regular expression; answers path:line: text."
    parameters = schema(
        ["pattern"],
        pattern={"type": "string", "description": "Python regular expression."},
        path={
            "type": "string",
            "description": "Folder or file to search; `.` for all.",
        },
    )

    def __init__(self, files: StagedFiles) -> None:
        self.files = files

    def __call__(self, pattern: str, path: str = ".") -> ToolResult:
        try:
            expression = re.compile(pattern)
        except re.error as e:
            raise Refused(f"not a regular expression: {e}") from e

        start = self.files.path(path)
        prefix = start + "/" if start else ""
        root = self.files.search_root()
        hits: list[str] = []

        for name in self.files.paths():
            if name != start and not name.startswith(prefix):
                continue

            text = self._text(root, name)

            if text is None:
                continue

            for number, line in enumerate(text.splitlines(), 1):
                if expression.search(line):
                    hits.append(f"{name}:{number}: {line[:300]}")

                    if len(hits) >= MAX_MATCHES:
                        return ToolResult(
                            True,
                            "\n".join(hits) + "\n[more matches cut]",
                            f"{MAX_MATCHES}+ match(es)",
                        )

        return ToolResult(True, "\n".join(hits) or "no match", f"{len(hits)} match(es)")

    def _text(self, root: Path, name: str) -> str | None:
        if name in self.files.changes:
            return self.files.changes[name]

        file = root / name

        if not file.is_file() or file.is_symlink():
            return None

        if file.stat().st_size > MAX_FILE_BYTES:
            return None

        data = file.read_bytes()

        return None if b"\0" in data[:8000] else data.decode("utf-8", "replace")


class WriteStaged(Tool):
    name = "write_file"
    description = "Create or replace a file of the repository with the given content; the platform commits what you wrote."
    parameters = schema(
        ["path", "content"], path={"type": "string"}, content={"type": "string"}
    )

    def __init__(self, files: StagedFiles) -> None:
        self.files = files

    def __call__(self, path: str, content: str) -> ToolResult:
        found = self.files.path(path, write=True)

        if len(content.encode("utf-8")) > MAX_WRITE_BYTES:
            raise Refused(f"content larger than {MAX_WRITE_BYTES} bytes")

        if self.files.is_dir(found):
            raise Refused(f"{path} is a folder")

        self.files.write(found, content)

        return ToolResult(
            True, f"wrote {path} ({len(content)} characters)", f"wrote {path}"
        )


class PatchStaged(Tool):
    name = "patch_file"
    description = "Replace one exact occurrence of `old` with `new` in a file; `old` must appear exactly once."
    parameters = schema(
        ["path", "old", "new"],
        path={"type": "string"},
        old={"type": "string"},
        new={"type": "string"},
    )

    def __init__(self, files: StagedFiles) -> None:
        self.files = files

    def __call__(self, path: str, old: str, new: str) -> ToolResult:
        found = self.files.path(path, write=True)
        text = self.files.read(found)

        if text is None:
            raise Refused(f"{path} is not a text file of the repository")

        count = text.count(old) if old else 0

        if count != 1:
            raise Refused(f"`old` appears {count} times in {path}; it must appear once")

        self.files.write(found, text.replace(old, new, 1))

        return ToolResult(True, f"patched {path}", f"patched {path}")


class FinishStaged(Finish):
    description = "End the work. `summary` says what was changed and why, or why it could not be fixed; the platform then commits the files you wrote and the app's CI tests them."


def staged_toolset(files: StagedFiles) -> Toolset:
    """List, read, search, write and patch the files, and finish: no command, no relock, no network."""
    return Toolset(
        [
            ListStaged(files),
            ReadStaged(files),
            SearchStaged(files),
            WriteStaged(files),
            PatchStaged(files),
            FinishStaged(),
        ]
    )


__all__ = [
    "FinishStaged",
    "ListStaged",
    "PatchStaged",
    "ReadStaged",
    "SearchStaged",
    "StagedFiles",
    "WriteStaged",
    "staged_toolset",
]
