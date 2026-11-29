"""action_platform.core.scaffold.publisher — pushing a generated project through the source host."""

from __future__ import annotations

import sys
import unittest

from action_platform.core.exception import TemplateError
from action_platform.core.flow.local.repository import Repository
from action_platform.core.scaffold import publisher
from action_platform.providers.source.generic import SourceGeneric
from tests.support import TempCase


class FakeHost:
    name = "fake"
    repo = "owner/demo"

    def __init__(self) -> None:
        self.created: list = []

    def create_repository(self, repo, description="", private=False):
        self.created.append((repo, description, private))
        return f"https://example.com/{repo}.git"


class PushProjectTest(TempCase):
    def test_bootstraps_git_and_creates_the_remote(self):
        (self.tmp_path / "platform.toml").write_text(
            '[project]\nname = "demo"\nlanguage = "python"\n[source_host]\nkind = "github"\nrepo = "owner/demo"\n',
            encoding="utf-8",
        )
        (self.tmp_path / "README.md").write_text("# demo\n", encoding="utf-8")
        host = FakeHost()
        pushed: dict = {}
        self.patch(
            publisher.Config,
            "from_toml",
            classmethod(lambda cls, p: type("C", (), {"source_host": host})()),
        )
        self.patch(
            Repository,
            "push_upstream",
            lambda self, branch, remote="origin": pushed.update(branch=branch),
        )

        url = publisher.push_project(self.tmp_path, private=True)
        repo = Repository(self.tmp_path)

        self.assertEqual(url, "https://example.com/owner/demo.git")
        self.assertEqual(host.created, [("owner/demo", "", True)])
        self.assertEqual(pushed, {"branch": "main"})
        self.assertTrue(repo.is_clean())
        self.assertEqual(repo.remote_url(), url)
        self.assertEqual(repo.branch, "main")

    def test_a_host_that_cannot_create_repositories_is_refused(self):
        (self.tmp_path / "platform.toml").write_text(
            '[project]\nname = "demo"\nlanguage = "python"\n[source_host]\nkind = "generic"\nrepo = "owner/demo"\n',
            encoding="utf-8",
        )
        (self.tmp_path / "README.md").write_text("# demo\n", encoding="utf-8")
        host = SourceGeneric(repo="owner/demo")
        self.patch(
            publisher.Config,
            "from_toml",
            classmethod(lambda cls, p: type("C", (), {"source_host": host})()),
        )

        with self.assertRaises(TemplateError) as raised:
            publisher.push_project(self.tmp_path, private=True)

        self.assertIn("generic cannot create repositories", str(raised.exception))


class InitializeExecutableTest(TempCase):
    def write(self, rel: str, data: bytes, mode: int = 0o644) -> None:
        path = self.tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(mode)

    def modes(self) -> dict[str, str]:
        return Repository(self.tmp_path).file_modes()

    def test_scripts_are_committed_executable(self):
        self.write("manage.py", b"#!/usr/bin/env python\nprint(1)\n")
        self.write("README.md", b"# demo\n")
        self.write("src/main.rs", b"#![allow(dead_code)]\nfn main() {}\n")
        self.write("empty", b"")

        publisher.Publisher(self.tmp_path).initialize()

        modes = self.modes()
        self.assertEqual(modes["manage.py"], "100755")
        self.assertEqual(modes["README.md"], "100644")
        self.assertEqual(modes["src/main.rs"], "100644")
        self.assertEqual(modes["empty"], "100644")

    @unittest.skipIf(sys.platform == "win32", "no mode bits on Windows")
    def test_an_executable_bit_on_disk_is_kept(self):
        self.write("bin/run", b"echo hi\n", 0o755)

        publisher.Publisher(self.tmp_path).initialize()

        self.assertEqual(self.modes()["bin/run"], "100755")

    def test_executable_files_skips_symlinks_and_tracked_executables(self):
        self.write("a.sh", b"#!/bin/sh\n", 0o644)

        found = publisher.executable_files(
            self.tmp_path,
            {"a.sh": "100644", "b.sh": "100755", "link": "120000", "gone.sh": "100644"},
        )

        self.assertEqual(found, ["a.sh"])
