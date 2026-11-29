"""The files of a repository at one ref, read without a working copy: what a deploy target reads through `ctx.files`, and the view of a directory on disk."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path, PurePosixPath
from types import TracebackType


class RepoView(ABC):
    """Read-only files at `ref`. Paths are relative to the repository root, `/`-separated."""

    ref: str

    @abstractmethod
    def exists(self, path: str) -> bool:
        """Whether `path` is a file or a directory at the ref."""

    @abstractmethod
    def read_text(self, path: str) -> str | None:
        """The text of the file `path`; None when it is not there."""

    @abstractmethod
    def list(self, path: str = "") -> list[str]:
        """The paths of the files directly in the directory `path`, sorted; empty when it is not there."""

    @abstractmethod
    def materialize(self) -> Path:
        """A directory holding the files at the ref, made on the first call; `close` removes it when the view made it."""

    @abstractmethod
    def close(self) -> None:
        """Remove whatever the view put on disk."""

    def __enter__(self) -> RepoView:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self.close()


def clean(path: str) -> str:
    """`path` relative to the repository root, `/`-separated; one that climbs out of it is refused."""
    parts = [
        p
        for p in PurePosixPath(str(path).replace("\\", "/")).parts
        if p not in ("/", ".")
    ]

    if ".." in parts:
        raise ValueError(f"{path!r} leaves the repository")

    return "/".join(parts)


def parent(path: str) -> str:
    return path.rpartition("/")[0]


class LocalView(RepoView):
    """A directory on disk: the CLI's checkout, or a tree a view unpacked."""

    def __init__(self, root: Path, ref: str = "") -> None:
        self.root = Path(root)
        self.ref = ref

    def _path(self, path: str) -> Path:
        found = clean(path)

        return self.root / found if found else self.root

    def exists(self, path: str) -> bool:
        return self._path(path).exists()

    def read_text(self, path: str) -> str | None:
        file = self._path(path)

        if not file.is_file():
            return None

        return file.read_text(encoding="utf-8", errors="replace")

    def list(self, path: str = "") -> list[str]:
        folder = self._path(path)

        if not folder.is_dir():
            return []

        return sorted(
            p.relative_to(self.root).as_posix() for p in folder.iterdir() if p.is_file()
        )

    def materialize(self) -> Path:
        return self.root

    def close(self) -> None:
        return None
