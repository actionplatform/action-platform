"""action_platform.providers.source — the whole tree of a ref in one request, and its archive unpacked."""

from __future__ import annotations

import io
import tarfile
import unittest
from pathlib import Path
from unittest import mock

from action_platform.abc.source_host import ReadsTree
from action_platform.providers.source import rest
from action_platform.providers.source.bitbucket import SourceBitbucket
from action_platform.providers.source.github import SourceGithub
from action_platform.providers.source.gitlab import TREE_PAGES, SourceGitlab
from action_platform.testing.fixtures import TempCase


def tarball(files: dict[str, str], top: str = "acme-x-abc123") -> bytes:
    out = io.BytesIO()

    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(f"{top}/{name}" if top else name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))

    return out.getvalue()


class TreeTest(unittest.TestCase):
    def test_github_answers_the_blobs_of_the_recursive_tree(self):
        host = SourceGithub(repo="acme/x", token="ghp")
        rows = {
            "tree": [
                {"path": "src", "type": "tree"},
                {"path": "src/app.py", "type": "blob"},
                {"path": "template.yaml", "type": "blob"},
                {"path": "vendor/lib", "type": "commit"},
            ],
            "truncated": False,
        }

        with mock.patch.object(rest, "call", return_value=rows) as call:
            found = host.tree("acme/x", "abc123")

        self.assertIn(
            "/repos/acme/x/git/trees/abc123?recursive=1", call.call_args[0][1]
        )
        self.assertEqual(found, ["src/app.py", "template.yaml"])

    def test_github_says_none_when_it_cut_the_tree_short(self):
        host = SourceGithub(repo="acme/x", token="ghp")

        with mock.patch.object(
            rest, "call", return_value={"tree": [], "truncated": True}
        ):
            self.assertIsNone(host.tree("acme/x", "abc123"))

    def test_gitlab_pages_the_recursive_tree(self):
        host = SourceGitlab(repo="g/sub/x", token="glpat")
        rows = [
            {"path": "src", "type": "tree"},
            {"path": "src/app.py", "type": "blob"},
        ]

        with mock.patch.object(rest, "get_pages", return_value=rows) as pages:
            found = host.tree("g/sub/x", "v1.0.0")

        self.assertIn(
            "g%2Fsub%2Fx/repository/tree?recursive=true&ref=v1.0.0",
            pages.call_args[0][0],
        )
        self.assertEqual(found, ["src/app.py"])

    def test_gitlab_says_none_past_the_pages_it_reads(self):
        host = SourceGitlab(repo="g/x", token="glpat")
        rows = [{"path": f"f{i}", "type": "blob"} for i in range(TREE_PAGES * 100)]

        with mock.patch.object(rest, "get_pages", return_value=rows):
            self.assertIsNone(host.tree("g/x", "main"))

    def test_bitbucket_does_not_read_trees(self):
        self.assertTrue(isinstance(SourceGithub(repo="a/b", token="t"), ReadsTree))
        self.assertTrue(isinstance(SourceGitlab(repo="a/b", token="t"), ReadsTree))
        self.assertFalse(
            isinstance(SourceBitbucket(repo="a/b", token="t", username="u"), ReadsTree)
        )


class ArchiveTest(TempCase):
    def download(self, body: bytes):
        urls: list[str] = []

        def write(url, headers, dest: Path) -> None:
            urls.append(url)
            dest.write_bytes(body)

        return urls, write

    def test_github_unpacks_the_tarball_without_its_top_folder(self):
        urls, write = self.download(
            tarball({"template.yaml": "stack\n", "src/app.py": "x\n"})
        )
        dest = Path(self.tmp_path) / "tree"

        with mock.patch.object(rest, "download", write):
            SourceGithub(repo="acme/x", token="ghp").archive("acme/x", "abc123", dest)

        self.assertTrue(urls[0].endswith("/repos/acme/x/tarball/abc123"))
        self.assertEqual(
            (dest / "template.yaml").read_text(encoding="utf-8"), "stack\n"
        )
        self.assertTrue((dest / "src" / "app.py").is_file())

    def test_gitlab_unpacks_the_archive_of_the_sha(self):
        urls, write = self.download(tarball({"a.txt": "a"}, top="x-v1-abc"))
        dest = Path(self.tmp_path) / "tree"

        with mock.patch.object(rest, "download", write):
            SourceGitlab(repo="g/x", token="glpat").archive("g/x", "abc", dest)

        self.assertIn("g%2Fx/repository/archive.tar.gz?sha=abc", urls[0])
        self.assertTrue((dest / "a.txt").is_file())

    def test_a_member_that_climbs_out_is_skipped(self):
        _, write = self.download(tarball({"../../evil": "x", "ok.txt": "ok"}))
        dest = Path(self.tmp_path) / "deep" / "tree"

        with mock.patch.object(rest, "download", write):
            SourceGithub(repo="acme/x", token="ghp").archive("acme/x", "abc", dest)

        self.assertTrue((dest / "ok.txt").is_file())
        self.assertFalse((Path(self.tmp_path) / "evil").exists())
        self.assertFalse((dest.parent / "evil").exists())


if __name__ == "__main__":
    unittest.main()
