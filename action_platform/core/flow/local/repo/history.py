"""The working tree and its commits: what changed, what was committed, recording new commits."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from action_platform.core.flow.local.repo.runner import GitCommands, checked

NO_COMMITS = ("does not have any commits yet",)


class History(GitCommands):
    def is_clean(self) -> bool:
        return self.run(["status", "--porcelain"]) == ""

    def changed_files(self) -> list[str]:
        args = ["status", "--porcelain=v1", "--untracked-files=all", "-z"]
        out = checked(self.attempt(args), args).stdout

        return sorted({entry[3:] for entry in out.split("\0") if len(entry) > 3})

    def commits_since(
        self, ref: str | None, paths: list[str] | None = None
    ) -> list[str]:
        args = ["log", f"{ref}..HEAD" if ref else "HEAD", "--pretty=format:%s"]

        if paths:
            args += ["--", *paths]

        return [line for line in self.run(args).split("\n") if line]

    def messages_since(self, ref: str | None) -> list[str]:
        args = ["log", f"{ref}..HEAD" if ref else "HEAD", "--pretty=format:%B%x00"]

        return [m.strip() for m in self.run(args).split("\0") if m.strip()]

    def subjects(self, *revisions: str, ancestry_path: str | None = None) -> list[str]:
        args = ["log", *revisions, "--pretty=format:%s"]

        if ancestry_path:
            args.insert(1, f"--ancestry-path={ancestry_path}")

        return [line for line in self.run(args).split("\n") if line.strip()]

    def first_commit_adding(self, relative: str) -> str | None:
        out = self.lookup(
            ["log", "--diff-filter=A", "--format=%H", "--", relative],
            markers=NO_COMMITS,
        )
        lines = (out or "").splitlines()

        return lines[-1] if lines else None

    def add(self, paths: list[str]) -> None:
        self.run(["add", "--", *paths])

    def add_all(self) -> None:
        self.run(["add", "-A"])

    def file_modes(self) -> dict[str, str]:
        """Every path in the index with its git mode (`100644`, `100755`, `120000`…)."""
        out = self.run(["ls-files", "--stage", "-z"])
        modes = {}

        for entry in out.split("\0"):
            meta, _, name = entry.partition("\t")

            if name:
                modes[name] = meta.split(" ", 1)[0]

        return modes

    def mark_executable(self, paths: list[str]) -> None:
        """Record the executable bit in the index, which holds wherever `chmod` is a no-op."""
        if paths:
            self.run(["update-index", "--chmod=+x", "--", *paths])

    def blob_at(self, relative: str, ref: str = "HEAD") -> str:
        """The blob id of `relative` at `ref`, empty when the file is not there."""
        result = self.attempt(["rev-parse", "--verify", "-q", f"{ref}:{relative}"])

        return result.stdout.strip() if result.returncode == 0 else ""

    def merge_text(self, ours: str, base_blob: str, theirs: str) -> str | None:
        """`theirs` replayed onto `ours` from the common `base_blob` with a three-way merge; None when the two sides conflict."""
        args = ["cat-file", "blob", base_blob]
        base = checked(self.attempt(args), args).stdout
        folder = Path(tempfile.mkdtemp(prefix="ap-merge-"))

        try:
            files = []

            for name, text in (("ours", ours), ("base", base), ("theirs", theirs)):
                file = folder / name
                file.write_text(text, encoding="utf-8")
                files.append(str(file))

            result = self.attempt(["merge-file", "-p", "-q", *files])
        finally:
            shutil.rmtree(folder, ignore_errors=True)

        return result.stdout if result.returncode == 0 else None

    def commit(self, message: str) -> None:
        self.run(["commit", "-m", message, "--end-of-options"])
