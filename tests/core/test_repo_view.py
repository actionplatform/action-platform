"""action_platform.core.repo_view and remote_view — a repository's files at one ref, on disk, through the host, from a shallow clone."""

from __future__ import annotations

from pathlib import Path

from action_platform.core.context import Context, Deferred
from action_platform.core.remote_view import CloneView, HostView
from action_platform.core.repo_view import LocalView, clean
from action_platform.testing.fixtures import TempCase, git, repo_with_origin


class Host:
    def __init__(self, files: dict[str, str], truncated: bool = False) -> None:
        self.files = files
        self.truncated = truncated
        self.calls: list[tuple] = []

    def tree(self, repo: str, ref: str) -> list[str] | None:
        self.calls.append(("tree", ref))

        return None if self.truncated else list(self.files)

    def file(self, repo: str, ref: str, path: str) -> str | None:
        self.calls.append(("file", path))

        return self.files.get(path)

    def archive(self, repo: str, ref: str, dest: Path) -> None:
        self.calls.append(("archive", ref))

        for name, text in self.files.items():
            (dest / name).parent.mkdir(parents=True, exist_ok=True)
            (dest / name).write_text(text, encoding="utf-8")


FILES = {"platform.toml": "[project]\n", "src/app.py": "x\n", "pyproject.toml": "y\n"}


class LocalViewTest(TempCase):
    def test_reads_lists_and_answers_none_for_what_is_missing(self):
        (self.tmp_path / "src").mkdir()
        (self.tmp_path / "src" / "app.py").write_text("x\n", encoding="utf-8")
        (self.tmp_path / "a.txt").write_text("a", encoding="utf-8")
        view = LocalView(self.tmp_path)

        self.assertEqual(view.read_text("a.txt"), "a")
        self.assertIsNone(view.read_text("missing.txt"))
        self.assertIsNone(view.read_text("src"))
        self.assertTrue(view.exists("src"))
        self.assertEqual(view.list(), ["a.txt"])
        self.assertEqual(view.list("src"), ["src/app.py"])
        self.assertEqual(view.materialize(), self.tmp_path)

    def test_a_path_that_climbs_out_is_refused(self):
        with self.assertRaises(ValueError):
            LocalView(self.tmp_path).read_text("../secret")

        self.assertEqual(clean("./src//app.py"), "src/app.py")


class HostViewTest(TempCase):
    def test_one_tree_request_and_each_file_fetched_once(self):
        host = Host(FILES)
        view = HostView(host, "acme/x", "v1.0.0", at="abc123")

        self.assertTrue(view.exists("platform.toml"))
        self.assertTrue(view.exists("src"))
        self.assertFalse(view.exists("poetry.lock"))
        self.assertEqual(view.read_text("src/app.py"), "x\n")
        self.assertEqual(view.read_text("src/app.py"), "x\n")
        self.assertIsNone(view.read_text("poetry.lock"))
        self.assertEqual(view.list(), ["platform.toml", "pyproject.toml"])
        self.assertEqual(view.list("src"), ["src/app.py"])
        self.assertEqual(host.calls, [("tree", "abc123"), ("file", "src/app.py")])

    def test_a_tree_cut_short_reads_from_the_archive(self):
        host = Host(FILES, truncated=True)

        with HostView(host, "acme/x", "v1.0.0") as view:
            self.assertEqual(view.read_text("pyproject.toml"), "y\n")
            self.assertEqual(view.list("src"), ["src/app.py"])
            root = view.materialize()

        self.assertEqual([c[0] for c in host.calls], ["tree", "archive"])
        self.assertFalse(root.exists())

    def test_the_archive_is_unpacked_once_and_removed_on_close(self):
        host = Host(FILES)
        view = HostView(host, "acme/x", "v1.0.0")
        root = view.materialize()

        self.assertIs(view.materialize(), root)
        self.assertEqual((root / "src" / "app.py").read_text(encoding="utf-8"), "x\n")

        view.close()

        self.assertFalse(root.exists())
        self.assertEqual(host.calls, [("archive", "v1.0.0")])


class CloneViewTest(TempCase):
    def test_reads_the_tag_from_a_shallow_clone_removed_on_close(self):
        work = repo_with_origin(self.tmp_path, {"template.yaml": "tagged\n"})
        git(work, "tag", "-a", "v0.1.1", "-m", "v0.1.1")
        (work / "template.yaml").write_text("head\n", encoding="utf-8")
        git(work, "commit", "-qam", "fix: head")
        git(work, "push", "-q", "--tags", "origin", "main")

        with CloneView(str(self.tmp_path / "origin.git"), "v0.1.1") as view:
            self.assertEqual(view.read_text("template.yaml"), "tagged\n")
            self.assertFalse(view.exists(".git"))
            root = view.materialize()

        self.assertFalse(root.exists())


class DeferredRootTest(TempCase):
    def test_the_root_is_made_only_when_read_and_only_once(self):
        made: list[int] = []

        def make() -> Path:
            made.append(1)

            return self.tmp_path

        files = LocalView(self.tmp_path)
        ctx = Context(repo_root=Deferred(make), files=files)

        self.assertEqual(made, [])
        self.assertIs(ctx.files, files)
        self.assertEqual(ctx.repo_root, self.tmp_path)
        self.assertEqual(ctx.repo_root, self.tmp_path)
        self.assertEqual(made, [1])

    def test_a_plain_root_reads_its_files_from_disk(self):
        (self.tmp_path / "a.txt").write_text("a", encoding="utf-8")
        ctx = Context(repo_root=self.tmp_path)

        self.assertEqual(ctx.files.read_text("a.txt"), "a")
