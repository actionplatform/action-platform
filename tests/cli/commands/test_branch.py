"""action_platform.cli.commands.branch — options reach GitFlow.start and the worktree is reported."""

from __future__ import annotations

from pathlib import Path
from unittest import mock

from action_platform.cli.commands import branch
from action_platform.core.flow.workflow import Branch, GitFlow
from tests.support import TempCase, git, repo_with_origin


class BranchCommandTest(TempCase):
    def test_options_reach_start(self):
        repo = repo_with_origin(self.tmp_path)
        self.patch(Path, "cwd", classmethod(lambda cls: repo))

        with mock.patch.object(
            GitFlow, "start", return_value=Branch("feature/1", "main", False)
        ) as start:
            branch.run(
                "feature",
                "1",
                None,
                push=False,
                from_ref="origin/main",
                worktree=self.tmp_path / "wt",
            )

        start.assert_called_once_with(
            "feature",
            "1",
            None,
            push=False,
            from_ref="origin/main",
            worktree=self.tmp_path / "wt",
        )

    def test_creates_the_worktree(self):
        repo = repo_with_origin(self.tmp_path)
        self.patch(Path, "cwd", classmethod(lambda cls: repo))
        target = self.tmp_path / "wt"

        with self.assertLogs("action_platform", level="INFO") as logs:
            branch.run("feature", "2", None, push=False, from_ref=None, worktree=target)

        self.assertEqual(git(target, "rev-parse", "--abbrev-ref", "HEAD"), "feature/2")
        self.assertTrue(any(str(target.resolve()) in line for line in logs.output))
