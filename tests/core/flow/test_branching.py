"""action_platform.core.flow.workflow — branch naming and base resolution against a throwaway origin."""

from __future__ import annotations

import unittest

from action_platform.core.flow.local.repository import Repository
from action_platform.core.flow.workflow import BranchError, GitFlow, branch_name
from tests.support import TempCase, git, repo_with_origin


class BranchNameTest(unittest.TestCase):
    def test_builds_kind_code_slug(self):
        self.assertEqual(branch_name("feature", "42"), "feature/42")
        self.assertEqual(
            branch_name("hotfix", "PROJ-7", "Fix Login!"), "hotfix/PROJ-7-fix-login"
        )
        self.assertEqual(branch_name("release", "1.4.0"), "release/1.4.0")

    def test_rejects_unknown_kind_and_bad_code(self):
        with self.assertRaises(BranchError):
            branch_name("wip", "1")
        with self.assertRaises(BranchError):
            branch_name("feature", "bad code")


class StartBranchTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = repo_with_origin(self.tmp_path)

    def test_feature_starts_from_default_when_no_develop(self):
        branch = GitFlow(self.repo).start("feature", "42", "login")

        self.assertEqual(branch.name, "feature/42-login")
        self.assertEqual(branch.base, "main")
        self.assertEqual(
            git(self.repo, "rev-parse", "--abbrev-ref", "HEAD"), "feature/42-login"
        )
        self.assertIn(
            "feature/42-login", git(self.repo, "ls-remote", "--heads", "origin")
        )

    def test_feature_from_develop_and_hotfix_from_main(self):
        git(self.repo, "checkout", "-qb", "develop")
        git(self.repo, "push", "-q", "-u", "origin", "develop")
        git(self.repo, "checkout", "-q", "main")

        self.assertEqual(
            GitFlow(self.repo).start("feature", "1", push=False).base, "develop"
        )

        git(self.repo, "checkout", "-q", "main")
        self.assertEqual(
            GitFlow(self.repo).start("hotfix", "2", push=False).base, "main"
        )

    def test_refuses_dirty_tree_and_duplicates(self):
        GitFlow(self.repo).start("feature", "9", push=False)
        git(self.repo, "checkout", "-q", "main")

        with self.assertRaisesRegex(BranchError, "already exists"):
            GitFlow(self.repo).start("feature", "9", push=False)

        (self.repo / "README.md").write_text("dirty\n", encoding="utf-8")

        with self.assertRaisesRegex(BranchError, "dirty"):
            GitFlow(self.repo).start("feature", "10", push=False)

    def test_default_branch_keeps_slashes(self):
        git(self.repo, "checkout", "-qb", "release/1.2")
        git(self.repo, "push", "-q", "origin", "release/1.2")
        git(self.repo, "remote", "set-head", "origin", "release/1.2")

        self.assertEqual(GitFlow(Repository(self.repo)).default_branch(), "release/1.2")


class StartFromRefTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = repo_with_origin(self.tmp_path)
        self.other = self.tmp_path / "other"

    def test_from_ref_leaves_the_base_to_the_worktree_that_holds_it(self):
        git(self.repo, "checkout", "-qb", "scratch")
        git(self.repo, "worktree", "add", "-q", str(self.other), "main")

        branch = GitFlow(self.repo).start(
            "feature", "5", push=False, from_ref="origin/main"
        )

        self.assertEqual(branch.name, "feature/5")
        self.assertIsNone(branch.path)
        self.assertEqual(
            git(self.repo, "rev-parse", "--abbrev-ref", "HEAD"), "feature/5"
        )
        self.assertEqual(git(self.other, "rev-parse", "--abbrev-ref", "HEAD"), "main")

    def test_from_ref_tracks_nothing_until_pushed(self):
        GitFlow(self.repo).start("feature", "6", push=False, from_ref="origin/main")

        self.assertEqual(
            Repository(self.repo).attempt(["config", "branch.feature/6.merge"]).stdout,
            "",
        )

        git(self.repo, "checkout", "-q", "main")
        GitFlow(self.repo).start("feature", "7", from_ref="main")

        self.assertIn("feature/7", git(self.repo, "ls-remote", "--heads", "origin"))

    def test_refuses_a_ref_that_is_not_the_kinds_base(self):
        git(self.repo, "checkout", "-qb", "develop")
        git(self.repo, "push", "-q", "-u", "origin", "develop")
        git(self.repo, "checkout", "-q", "main")

        with self.assertRaisesRegex(BranchError, "develop or origin/develop"):
            GitFlow(self.repo).start("feature", "8", push=False, from_ref="origin/main")

        self.assertFalse(Repository(self.repo).local_branch_exists("feature/8"))

    def test_refuses_an_unknown_ref(self):
        git(self.repo, "checkout", "-qb", "scratch")
        git(self.repo, "branch", "-q", "-D", "main")

        with self.assertRaisesRegex(BranchError, "does not resolve"):
            GitFlow(self.repo).start("feature", "9", push=False, from_ref="main")


class StartInWorktreeTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = repo_with_origin(self.tmp_path)
        self.target = self.tmp_path / "wt"

    def test_creates_the_branch_in_a_new_worktree(self):
        (self.repo / "later.txt").write_text("x\n", encoding="utf-8")
        git(self.repo, "add", "later.txt")
        git(self.repo, "commit", "-qm", "chore: local only")

        branch = GitFlow(self.repo).start(
            "feature", "11", "wt", push=True, worktree=self.target
        )

        self.assertEqual(branch.path, self.target.resolve())
        self.assertEqual(
            git(self.target, "rev-parse", "--abbrev-ref", "HEAD"), "feature/11-wt"
        )
        self.assertEqual(
            git(self.target, "rev-parse", "HEAD"),
            git(self.repo, "rev-parse", "origin/main"),
        )
        self.assertEqual(git(self.repo, "rev-parse", "--abbrev-ref", "HEAD"), "main")
        self.assertIn("feature/11-wt", git(self.repo, "ls-remote", "--heads", "origin"))
        self.assertEqual(
            git(self.target, "rev-parse", "--abbrev-ref", "@{upstream}"),
            "origin/feature/11-wt",
        )

    def test_works_with_a_dirty_checkout_and_from_inside_a_worktree(self):
        (self.repo / "README.md").write_text("dirty\n", encoding="utf-8")

        GitFlow(self.repo).start("feature", "12", push=False, worktree=self.target)

        nested = self.tmp_path / "wt2"
        GitFlow(self.target).start("feature", "13", push=False, worktree=nested)

        self.assertEqual(git(nested, "rev-parse", "--abbrev-ref", "HEAD"), "feature/13")
        self.assertTrue((self.repo / ".git" / "hooks" / "commit-msg").exists())

    def test_refuses_a_non_empty_path(self):
        self.target.mkdir()
        (self.target / "keep.txt").write_text("x\n", encoding="utf-8")

        with self.assertRaisesRegex(BranchError, "not empty"):
            GitFlow(self.repo).start("feature", "14", push=False, worktree=self.target)

        self.assertFalse(Repository(self.repo).local_branch_exists("feature/14"))

    def test_accepts_an_empty_existing_directory(self):
        self.target.mkdir()

        GitFlow(self.repo).start("feature", "15", push=False, worktree=self.target)

        self.assertTrue((self.target / "README.md").exists())
