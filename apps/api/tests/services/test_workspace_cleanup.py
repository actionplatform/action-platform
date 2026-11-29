"""app.services.workspace.cleanup — the clones older versions kept per app, removed once idle."""

from __future__ import annotations

import os
import time

from action_platform.testing.fixtures import TempCase
from app.services.workspace.cleanup import old_clones, remove_old_clones


class CleanupTest(TempCase):
    def setUp(self):
        super().setUp()
        self.root = self.tmp_path / "workspaces"
        self.root.mkdir()

    def folder(self, name: str, age: float = 7200) -> None:
        path = self.root / name
        (path / ".git").mkdir(parents=True)
        then = time.time() - age
        os.utime(path, (then, then))

    def test_every_idle_clone_is_removed_and_a_recent_one_stays(self):
        self.folder("01app")
        self.folder("02app")
        self.folder("in-use", age=10)
        (self.root / "link").symlink_to(self.tmp_path)

        self.assertEqual(remove_old_clones(self.root), ["01app", "02app"])
        self.assertTrue((self.root / "in-use").is_dir())
        self.assertTrue((self.root / "link").is_symlink())
        self.assertFalse((self.root / "01app").exists())

    def test_a_missing_root_has_nothing_to_remove(self):
        self.assertEqual(old_clones(self.tmp_path / "none"), [])
