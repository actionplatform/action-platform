"""app.services.workspace.cleanup — the clones no registered app points at."""

from __future__ import annotations

import os
import time
from types import SimpleNamespace
from unittest import mock

from action_platform.testing.fixtures import TempCase
from app.services.workspace.cleanup import orphaned, remove_orphaned


class CleanupTest(TempCase):
    def setUp(self):
        super().setUp()
        self.root = self.tmp_path / "workspaces"
        self.root.mkdir()
        self.registry = mock.Mock(workspaces=self.root)
        self.registry.list.return_value = [
            SimpleNamespace(path=str(self.root / "known"))
        ]

    def folder(self, name: str, age: float = 7200) -> None:
        path = self.root / name
        (path / ".git").mkdir(parents=True)
        then = time.time() - age
        os.utime(path, (then, then))

    def test_only_an_old_clone_no_app_points_at_is_removed(self):
        self.folder("known")
        self.folder("gone")
        self.folder("adopting", age=10)
        (self.root / "link").symlink_to(self.tmp_path)

        self.assertEqual(remove_orphaned(self.registry), ["gone"])
        self.assertTrue((self.root / "known").is_dir())
        self.assertTrue((self.root / "adopting").is_dir())
        self.assertTrue((self.root / "link").is_symlink())
        self.assertFalse((self.root / "gone").exists())

    def test_a_missing_root_has_nothing_to_remove(self):
        self.registry.workspaces = self.tmp_path / "none"

        self.assertEqual(orphaned(self.registry), [])
