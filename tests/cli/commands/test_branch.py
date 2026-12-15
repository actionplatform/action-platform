"""action_platform.cli.commands.branch — options reach GitFlow.start and the worktree is reported."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import typer

from action_platform.cli.commands import branch
from action_platform.core.flow.workflow import Branch, BranchError, GitFlow
from action_platform.remote.credentials import Credentials
from action_platform.remote.schemas import BranchStarted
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


class InWorktreeOptionTest(TempCase):
    def test_flag_means_the_default_folder(self):
        repo = repo_with_origin(self.tmp_path)
        self.patch(Path, "cwd", classmethod(lambda cls: repo))

        with mock.patch.object(
            GitFlow, "start", return_value=Branch("feature/1", "main")
        ) as start:
            branch.run(
                "feature",
                "1",
                None,
                push=False,
                from_ref=None,
                worktree=None,
                in_worktree=True,
            )

        start.assert_called_once_with(
            "feature", "1", None, push=False, from_ref=None, worktree=True
        )

    def test_refuses_both_options(self):
        with self.assertRaises(typer.BadParameter):
            branch.run(
                "feature",
                "1",
                None,
                push=False,
                from_ref=None,
                worktree=self.tmp_path / "wt",
                in_worktree=True,
            )


class ReleaseBranchTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = repo_with_origin(self.tmp_path)
        self.patch(Path, "cwd", classmethod(lambda cls: self.repo))

    def test_logged_in_the_platform_creates_it_on_the_host(self):
        calls: list = []
        repo = self.repo

        class Platform:
            def start_branch(self, id, kind, code, slug, push):
                calls.append((id, kind, code, slug, push))
                git(repo, "push", "-q", "origin", "release/1.4.0")

                return BranchStarted(branch="release/1.4.0", base="main", pushed=True)

        self.patch(branch.credentials, "load", lambda: Credentials("https://p", "t"))
        self.patch(
            branch,
            "_remote_app",
            lambda app: (Platform(), None, SimpleNamespace(registry_id="a1")),
        )

        with mock.patch.object(
            GitFlow, "start", wraps=GitFlow(self.repo).start
        ) as start:
            branch.run(
                "release", "1.4.0", None, push=True, from_ref=None, worktree=None
            )

        self.assertFalse(start.call_args.kwargs["push"])
        self.assertEqual(calls, [("a1", "release", "1.4.0", None, True)])
        self.assertEqual(
            git(self.repo, "rev-parse", "--abbrev-ref", "release/1.4.0@{upstream}"),
            "origin/release/1.4.0",
        )

    def test_without_a_platform_it_refuses_and_says_why(self):
        self.patch(branch.credentials, "load", lambda: None)

        with self.assertRaisesRegex(BranchError, "GitHub App.*action-platform login"):
            branch.run(
                "release", "1.4.0", None, push=True, from_ref=None, worktree=None
            )

        self.assertEqual(git(self.repo, "branch", "--list", "release/1.4.0"), "")

    def test_no_push_creates_it_locally_without_a_platform(self):
        self.patch(branch.credentials, "load", lambda: None)

        branch.run("release", "1.4.0", None, push=False, from_ref=None, worktree=None)

        self.assertEqual(
            git(self.repo, "rev-parse", "--abbrev-ref", "HEAD"), "release/1.4.0"
        )
        self.assertEqual(
            git(self.repo, "ls-remote", "--heads", "origin", "release/1.4.0"), ""
        )
