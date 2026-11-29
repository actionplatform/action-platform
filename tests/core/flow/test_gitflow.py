"""action_platform.core.flow.gitflow — the rules, and hook installation."""

from __future__ import annotations

import os
import subprocess
import unittest
from pathlib import Path

import action_platform
from action_platform.core.flow import gitflow
from action_platform.core.flow.workflow import GitFlow
from tests.support import TempCase, git, git_repo, repo_with_origin

HOOK = Path(action_platform.__file__).parent / "hooks" / "gitflow.sh"


class RulesTest(unittest.TestCase):
    def test_branch_names(self):
        self.assertIsNone(gitflow.check_branch("feature/42-login"))
        self.assertIsNone(gitflow.check_branch("main"))
        self.assertIsNotNone(gitflow.check_branch("wip"))
        self.assertIsNotNone(gitflow.check_branch("fix/1"))

    def test_commit_messages(self):
        self.assertIsNone(gitflow.check_commit("feat(api): x"))
        self.assertIsNone(gitflow.check_commit("Merge branch 'x'"))
        self.assertIsNotNone(gitflow.check_commit("update stuff"))
        self.assertIsNotNone(gitflow.check_commit("Feat: caps"))

    def test_protected_branches(self):
        self.assertIsNone(gitflow.check_protected("feature/1", "feat: x"))
        self.assertIsNone(gitflow.check_protected("main", "chore(release): 1.0.0"))
        self.assertIsNone(
            gitflow.check_protected(
                "main", "chore: bootstrap project from action-platform"
            )
        )
        self.assertIsNotNone(gitflow.check_protected("main", "feat: x"))
        self.assertIsNotNone(gitflow.check_protected("develop", "fix: y"))

    def test_a_sync_branch_merges_into_develop_only(self):
        self.assertTrue(gitflow.is_sync("chore/sync-master-0.69.0"))
        self.assertFalse(gitflow.is_sync("chore/12-sync"))
        self.assertIsNone(gitflow.check_branch("chore/sync-master-0.69.0"))
        self.assertIsNone(
            gitflow.check_target("chore/sync-main-1.2.3", "develop", "main", True)
        )
        self.assertIsNotNone(
            gitflow.check_target("chore/sync-main-1.2.3", "main", "main", True)
        )
        self.assertIsNotNone(
            gitflow.check_target("chore/sync-main-1.2.3", "main", "main", False)
        )
        self.assertIsNone(gitflow.check_target("chore/12-docs", "main", "main", False))

    def test_a_sync_branch_is_always_merged_with_a_merge_commit(self):
        self.assertEqual(gitflow.merge_method("chore/sync-main-1.2.3"), "merge")
        self.assertEqual(
            gitflow.merge_method("chore/sync-main-1.2.3", {"chore": "squash"}), "merge"
        )
        self.assertEqual(gitflow.merge_method("chore/12-docs"), "squash")

    def test_a_sync_branch_name_from_the_stable_branch_and_a_version_or_sha(self):
        self.assertEqual(
            gitflow.sync_branch("master", "0.69.0"), "chore/sync-master-0.69.0"
        )
        self.assertEqual(
            gitflow.sync_branch("main", "web/v0.61.0"), "chore/sync-main-web-v0.61.0"
        )
        self.assertTrue(gitflow.is_sync(gitflow.sync_branch("main", "abc1234")))

    def test_targets(self):
        self.assertIsNone(gitflow.check_target("feature/1", "develop", "main", True))
        self.assertIsNone(gitflow.check_target("feature/1", "main", "main", False))
        self.assertIsNotNone(gitflow.check_target("feature/1", "main", "main", True))
        self.assertIsNone(gitflow.check_target("hotfix/1", "main", "main", True))
        self.assertIsNone(gitflow.check_target("hotfix/1", "develop", "main", True))
        self.assertIsNone(gitflow.check_target("release/1.0", "main", "main", True))
        self.assertIsNone(gitflow.check_target("develop", "main", "main", True))
        self.assertIsNotNone(gitflow.check_target("main", "develop", "main", True))
        self.assertIsNotNone(gitflow.check_target("support/1", "main", "main", True))


class AuditOnProtectedTest(TempCase):
    def test_history_before_the_platform_install_is_not_audited(self):
        repo = git_repo(
            self.tmp_path / "legacy", {"README.md": "# x\n"}, "📦 PyPI: 0.1.0"
        )
        git(repo, "tag", "v0.1.0")
        (repo / "README.md").write_text("# y\n", encoding="utf-8")
        git(repo, "commit", "-qam", "📦 PyPI: Update version to 0.2.0")
        git(repo, "checkout", "-qb", "chore/1-configuration", "v0.1.0")
        (repo / "platform.toml").write_text("[project]\nname = 'x'\n", encoding="utf-8")
        git(repo, "add", "platform.toml")
        git(repo, "commit", "-qm", "chore(platform): install")
        git(repo, "checkout", "-q", "main")
        git(
            repo,
            "merge",
            "-q",
            "--no-ff",
            "-m",
            "Merge pull request #1",
            "chore/1-configuration",
        )

        report = GitFlow(repo).audit()

        self.assertEqual(report.problems, [])
        self.assertEqual(report.checked_commits, 1)

        (repo / "README.md").write_text("# z\n", encoding="utf-8")
        git(repo, "commit", "-qam", "bad message")

        self.assertEqual(len(GitFlow(repo).audit().problems), 1)

    def test_without_platform_commit_audits_since_the_last_tag(self):
        repo = git_repo(self.tmp_path / "plain", {"README.md": "# x\n"}, "chore: init")
        git(repo, "tag", "v1.0.0")
        (repo / "README.md").write_text("# y\n", encoding="utf-8")
        git(repo, "commit", "-qam", "feat: y")
        (repo / "README.md").write_text("# z\n", encoding="utf-8")
        git(repo, "commit", "-qam", "nope")

        report = GitFlow(repo).audit()

        self.assertEqual(report.checked_commits, 2)
        self.assertEqual(len(report.problems), 1)


class AuditBehindTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = repo_with_origin(self.tmp_path, {"a.txt": "a\n"}, "chore: init")
        git(self.repo, "push", "-q", "origin", "main:develop")
        (self.repo / "a.txt").write_text("fixed\n", encoding="utf-8")
        git(self.repo, "commit", "-qam", "fix(auth): expiry")
        git(self.repo, "push", "-q", "origin", "main")
        git(self.repo, "fetch", "-q", "origin")
        git(self.repo, "checkout", "-qb", "feature/7-x", "origin/develop")

    def test_the_audit_lists_what_develop_lacks_of_the_stable_branch(self):
        report = GitFlow(self.repo).audit()

        self.assertEqual(report.stable, "main")
        self.assertEqual([m.subject for m in report.behind], ["fix(auth): expiry"])
        self.assertTrue(report.ok)

    def test_a_synced_develop_is_not_behind(self):
        git(self.repo, "checkout", "-q", "-b", "chore/sync-main-1", "origin/develop")
        git(self.repo, "merge", "-q", "--no-ff", "-m", "Merge main", "origin/main")
        git(self.repo, "push", "-q", "origin", "HEAD:develop")
        git(self.repo, "fetch", "-q", "origin")

        self.assertEqual(GitFlow(self.repo).audit().behind, [])


@unittest.skipIf(os.name == "nt", "the shell hooks run under bash on POSIX runners")
class HookTargetTest(TempCase):
    def target(self, head: str, base: str, has_develop: str = "true") -> int:
        return subprocess.run(
            ["bash", str(HOOK), "target", head, base],
            env={**os.environ, "AP_HAS_DEVELOP": has_develop},
            capture_output=True,
        ).returncode

    def test_a_sync_branch_merges_into_develop_only(self):
        self.assertEqual(self.target("chore/sync-master-0.69.0", "develop"), 0)
        self.assertEqual(self.target("chore/sync-master-0.69.0", "master"), 1)
        self.assertEqual(self.target("chore/sync-main-abc1234", "main", "false"), 1)
        self.assertEqual(self.target("chore/12-docs", "develop"), 0)
