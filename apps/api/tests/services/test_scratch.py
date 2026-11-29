"""app.services.workspace.scratch — a clone that lives for one block."""

from __future__ import annotations

import subprocess
from unittest import mock

from action_platform.testing.fixtures import TempCase, git
from app.services.workspace.scratch import scratch_clone
from tests.support import seeded_repo


class ScratchCloneTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = seeded_repo(self.tmp_path)
        git(self.repo, "checkout", "-q", "main")

    def test_the_branch_is_cloned_and_removed_after(self):
        with scratch_clone(self.repo.as_uri(), "feature/1") as root:
            self.assertEqual(
                git(root, "rev-parse", "--abbrev-ref", "HEAD"), "feature/1"
            )
            self.assertTrue((root / "LAST_VERSION").is_file())
            self.assertIn("v1.2.3", git(root, "tag"))

        self.assertFalse(root.parent.exists())

    def test_a_failed_clone_leaves_nothing(self):
        folder = self.tmp_path / "scratch"
        folder.mkdir()

        with (
            mock.patch("tempfile.mkdtemp", return_value=str(folder)),
            self.assertRaises(subprocess.CalledProcessError),
            scratch_clone(self.repo.as_uri(), "nope"),
        ):
            self.fail("cloned a branch the remote lacks")

        self.assertFalse(folder.exists())
