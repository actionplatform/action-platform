"""The files of a repository at one ref without a clone of it: through the code host's API, or from a shallow clone of that ref alone."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Protocol

from action_platform.core.flow.local.git import check_ref
from action_platform.core.flow.local.repository import Repository
from action_platform.core.repo_view import LocalView, RepoView, clean, parent


class TreeHost(Protocol):
    def tree(self, repo: str, ref: str) -> list[str] | None: ...

    def archive(self, repo: str, ref: str, dest: Path) -> None: ...

    def file(self, repo: str, ref: str, path: str) -> str | None: ...


class HostView(RepoView):
    """`repo` at `ref` as its code host answers: the whole tree in one request, each file fetched once, the archive only when a directory is asked for. `at` is the commit the host reads, `ref` by default."""

    def __init__(
        self, host: TreeHost, repo: str, ref: str, at: str | None = None
    ) -> None:
        self.host = host
        self.repo = repo
        self.ref = ref
        self.at = at or ref
        self._paths: set[str] | None = None
        self._dirs: set[str] = set()
        self._listed = False
        self._texts: dict[str, str | None] = {}
        self._root: Path | None = None

    def _tree(self) -> set[str] | None:
        if not self._listed:
            found = self.host.tree(self.repo, self.at)
            self._listed = True

            if found is not None:
                self._paths = set(found)
                self._dirs = {d for p in found for d in _parents(p)}

        return self._paths

    def _disk(self) -> LocalView:
        return LocalView(self.materialize(), self.ref)

    def exists(self, path: str) -> bool:
        found, paths = clean(path), self._tree()

        if paths is None:
            return self._disk().exists(found)

        return not found or found in paths or found in self._dirs

    def read_text(self, path: str) -> str | None:
        found, paths = clean(path), self._tree()

        if paths is None:
            return self._disk().read_text(found)

        if found not in paths:
            return None

        if found not in self._texts:
            self._texts[found] = self.host.file(self.repo, self.at, found)

        return self._texts[found]

    def list(self, path: str = "") -> list[str]:
        found, paths = clean(path), self._tree()

        if paths is None:
            return self._disk().list(found)

        return sorted(p for p in paths if parent(p) == found)

    def materialize(self) -> Path:
        if self._root is None:
            dest = Path(tempfile.mkdtemp(prefix="ap-view-"))

            try:
                self.host.archive(self.repo, self.at, dest)
            except BaseException:
                shutil.rmtree(dest, ignore_errors=True)
                raise

            self._root = dest

        return self._root

    def close(self) -> None:
        if self._root is not None:
            shutil.rmtree(self._root, ignore_errors=True)
            self._root = None


class CloneView(RepoView):
    """`url` at the tag or branch `ref` from a shallow clone of that ref alone, without its `.git`, made on first use and removed on `close`: for a host without a tree API."""

    def __init__(self, url: str, ref: str) -> None:
        self.url = url
        self.ref = ref
        self._root: Path | None = None

    def _disk(self) -> LocalView:
        return LocalView(self.materialize(), self.ref)

    def exists(self, path: str) -> bool:
        return self._disk().exists(path)

    def read_text(self, path: str) -> str | None:
        return self._disk().read_text(path)

    def list(self, path: str = "") -> list[str]:
        return self._disk().list(path)

    def materialize(self) -> Path:
        if self._root is None:
            folder = Path(tempfile.mkdtemp(prefix="ap-clone-"))

            store, tree = folder / "git", folder / "tree"
            git = Repository(folder)

            try:
                git.run(
                    [
                        "clone",
                        "--quiet",
                        "--bare",
                        "--depth",
                        "1",
                        "--branch",
                        check_ref(self.ref),
                        "--end-of-options",
                        self.url,
                        str(store),
                    ]
                )
                tree.mkdir()
                git.run(
                    [
                        f"--git-dir={store}",
                        f"--work-tree={tree}",
                        "checkout",
                        "-f",
                        "HEAD",
                        "--",
                        ".",
                    ]
                )
            except BaseException:
                shutil.rmtree(folder, ignore_errors=True)
                raise

            shutil.rmtree(store, ignore_errors=True)
            self._root = tree

        return self._root

    def close(self) -> None:
        if self._root is not None:
            shutil.rmtree(self._root.parent, ignore_errors=True)
            self._root = None


def _parents(path: str) -> list[str]:
    parts = path.split("/")[:-1]

    return ["/".join(parts[: i + 1]) for i in range(len(parts))]
