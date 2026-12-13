from __future__ import annotations

import os
import subprocess
import unittest

from action_platform.core.flow import hooks
from action_platform.core.flow.local.repository import Repository
from action_platform.core.flow.workflow import GitFlow
from action_platform.core.process import resolve
from tests.support import GIT_IDENTITY, TempCase, git

ZERO = "0" * 40


class ShimTest(TempCase):
    def test_a_posix_sh_script_that_runs_the_module_with_the_given_python(self):
        text = hooks.shim("commit-msg", "C:/Python 3/python.exe")

        self.assertTrue(text.startswith("#!/bin/sh\n" + hooks.MARK + "\n"))
        self.assertIn("python='C:/Python 3/python.exe'\n", text)
        self.assertIn('"$python" -m action_platform hook commit-msg "$@"', text)
        self.assertNotIn("\r", text)
        self.assertNotIn("bash", text)

    def test_a_quote_in_the_interpreter_path_stays_quoted(self):
        self.assertIn(
            "python='/o'\\''neil/python'\n", hooks.shim("pre-commit", "/o'neil/python")
        )

    def test_pre_push_hands_its_stdin_to_both_hooks(self):
        text = hooks.shim("pre-push", "/py")

        self.assertIn("input=$(cat)", text)
        self.assertEqual(text.count("printf '%s\\n' \"$input\" |"), 2)

    def test_the_interpreter_is_this_python_with_forward_slashes(self):
        self.assertNotIn("\\", hooks.interpreter())


class ChecksTest(TempCase):
    def setUp(self):
        super().setUp()
        self.path = self.tmp_path / "repo"
        self.path.mkdir()
        git(self.path, "init", "-q", "-b", "master")
        self.repo = Repository(self.path)
        self.message = self.tmp_path / "COMMIT_EDITMSG"

    def write(self, text: str) -> str:
        self.message.write_text(text, encoding="utf-8")

        return str(self.message)

    def commit(self, subject: str) -> str:
        git(self.path, "commit", "-q", "--no-verify", "--allow-empty", "-m", subject)

        return git(self.path, "rev-parse", "HEAD")

    def test_pre_commit_checks_the_branch_name(self):
        git(self.path, "checkout", "-q", "-b", "wip")
        self.assertTrue(hooks.pre_commit(self.repo))

        git(self.path, "checkout", "-q", "-b", "feature/1-x")
        self.assertEqual(hooks.pre_commit(self.repo), [])

    def test_commit_msg_checks_the_first_line(self):
        self.assertEqual(
            hooks.commit_msg(self.repo, self.write("feat: x\n\nbody\n")), []
        )
        self.assertTrue(hooks.commit_msg(self.repo, self.write("update stuff\n")))

    def test_commit_msg_refuses_an_ai_trailer_and_ignores_comment_lines(self):
        trailer = "feat: x\n\nCo-Authored-By: Helper <noreply@anthropic.com>\n"

        self.assertTrue(hooks.commit_msg(self.repo, self.write(trailer)))
        self.assertEqual(
            hooks.commit_msg(self.repo, self.write("feat: x\n# On branch claude\n")),
            [],
        )

    def test_the_first_commit_on_a_protected_branch_is_allowed(self):
        self.assertEqual(hooks.commit_msg(self.repo, self.write("feat: start\n")), [])

    def test_later_commits_on_a_protected_branch_are_refused(self):
        self.commit("chore: bootstrap")

        problems = hooks.commit_msg(self.repo, self.write("feat: x\n"))

        self.assertEqual(len(problems), 1)
        self.assertIn("direct commits on 'master'", problems[0])
        self.assertEqual(
            hooks.commit_msg(self.repo, self.write("chore(release): 1.0.0\n")), []
        )

    def test_pre_push_checks_the_branch_and_the_commits_reaching_a_protected_one(self):
        base = self.commit("chore: bootstrap")
        head = self.commit("feat: direct")

        self.assertEqual(
            hooks.pre_push(
                self.repo, [f"refs/heads/feature/1 {head} refs/heads/feature/1 {ZERO}"]
            ),
            [],
        )
        self.assertTrue(
            hooks.pre_push(self.repo, [f"refs/heads/wip {head} refs/heads/wip {ZERO}"])
        )
        self.assertTrue(
            hooks.pre_push(
                self.repo, [f"refs/heads/master {head} refs/heads/master {base}"]
            )
        )
        self.assertEqual(
            hooks.pre_push(self.repo, ["", f"refs/tags/v1 {head} refs/tags/v1 {ZERO}"]),
            [],
        )
        self.assertEqual(
            hooks.pre_push(self.repo, [f"(delete) {ZERO} refs/heads/master {head}"]), []
        )


class InstalledHooksTest(TempCase):
    def setUp(self):
        super().setUp()
        self.path = self.tmp_path / "repo"
        self.path.mkdir()
        git(self.path, "init", "-q", "-b", "master")
        git(
            self.path,
            "commit",
            "-q",
            "--allow-empty",
            "--no-verify",
            "-m",
            "chore: bootstrap",
        )
        self.assertTrue(GitFlow(self.path).install_hooks())
        git(self.path, "checkout", "-q", "-b", "feature/1-x")

    def commit(self, subject: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            resolve(
                ["git", *GIT_IDENTITY, "commit", "-q", "--allow-empty", "-m", subject]
            ),
            cwd=self.path,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
        )

    def test_git_runs_the_shim_and_refuses_a_bad_message(self):
        refused = self.commit("update stuff")

        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("not a conventional commit", refused.stderr)

    def test_git_runs_the_shim_and_accepts_a_good_message(self):
        accepted = self.commit("feat: works ação")

        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertEqual(git(self.path, "log", "-1", "--format=%s"), "feat: works ação")


class InspectTest(TempCase):
    def setUp(self):
        super().setUp()
        self.path = self.tmp_path / "repo"
        self.path.mkdir()
        git(self.path, "init", "-q", "-b", "master")
        self.flow = GitFlow(self.path)
        self.directory = self.path / ".git" / "hooks"

    def old_hook(self, name: str, script: bool) -> None:
        hook = self.directory / name
        hook.write_text(
            f'#!/usr/bin/env bash\n{hooks.MARK}\n. "$(dirname "$0")/gitflow.sh"\n',
            encoding="utf-8",
        )
        hook.chmod(0o755)

        if script:
            (self.directory / "gitflow.sh").write_text("true\n", encoding="utf-8")
            (self.directory / "gitflow.sh").chmod(0o755)

    def test_a_fresh_install_has_no_faults(self):
        self.flow.install_hooks()

        self.assertEqual(self.flow.hook_faults(), [])
        self.assertEqual(hooks.inspect(self.directory), [])

    def test_a_hook_calling_a_missing_gitflow_sh_is_a_fault(self):
        self.old_hook("pre-commit", script=False)

        faults = self.flow.hook_faults()

        self.assertEqual(
            [str(f) for f in faults],
            ["git hook pre-commit: calls gitflow.sh, which does not exist"],
        )

    @unittest.skipIf(os.name == "nt", "Windows has no executable bit")
    def test_a_sibling_script_that_is_not_executable_is_a_fault(self):
        self.old_hook("pre-commit", script=True)
        (self.directory / "gitflow.sh").chmod(0o644)

        self.assertEqual(
            [f.problem for f in self.flow.hook_faults()],
            ["calls gitflow.sh, which is not executable"],
        )

    @unittest.skipIf(os.name == "nt", "Windows has no executable bit")
    def test_a_hook_that_is_not_executable_is_a_fault(self):
        self.flow.install_hooks()
        (self.directory / "commit-msg").chmod(0o644)

        self.assertEqual(
            [str(f) for f in self.flow.hook_faults()],
            ["git hook commit-msg: is not executable"],
        )

    def test_a_shim_whose_interpreter_is_gone_is_a_fault(self):
        self.flow.install_hooks()
        (self.directory / "pre-push").write_text(
            hooks.shim("pre-push", "/nowhere/python"), encoding="utf-8"
        )

        self.assertEqual(
            [f.problem for f in self.flow.hook_faults()],
            ["runs /nowhere/python, which is gone"],
        )

    def test_a_preserved_hook_calling_a_missing_script_is_a_fault(self):
        previous = self.directory / "pre-commit.pre-action-platform"
        previous.write_text(
            '#!/bin/sh\n. "$(dirname "$0")/lint.sh"\n', encoding="utf-8"
        )
        previous.chmod(0o755)

        self.assertEqual(
            [str(f) for f in self.flow.hook_faults()],
            [
                "git hook pre-commit.pre-action-platform: calls lint.sh, which does not exist"
            ],
        )

    def test_a_missing_hook_is_not_a_fault(self):
        self.assertEqual(self.flow.hook_faults(), [])

    def test_the_audit_reports_the_fault_without_failing(self):
        self.old_hook("pre-commit", script=False)
        git(
            self.path,
            "commit",
            "-q",
            "--allow-empty",
            "--no-verify",
            "-m",
            "feat: x",
        )

        report = self.flow.audit()

        self.assertTrue(report.ok)
        self.assertEqual(len(report.hooks), 1)

    def test_installing_repairs_a_hook_that_calls_a_missing_script(self):
        self.old_hook("pre-commit", script=False)

        self.flow.install_hooks()

        self.assertEqual(self.flow.hook_faults(), [])

    def test_a_versioned_hooks_directory_is_inspected_and_left_alone(self):
        versioned = self.path / ".githooks"
        versioned.mkdir()
        hook = versioned / "pre-commit"
        hook.write_text('#!/bin/sh\n. "$(dirname "$0")/gitflow.sh"\n', encoding="utf-8")
        hook.chmod(0o755)
        git(self.path, "add", ".githooks/pre-commit")
        git(self.path, "config", "core.hooksPath", ".githooks")

        report = self.flow.install_hooks()

        self.assertFalse(report)
        self.assertEqual(
            [f.problem for f in self.flow.hook_faults()],
            ["calls gitflow.sh, which does not exist"],
        )


class InstallRefusalTest(TempCase):
    def setUp(self):
        super().setUp()
        self.path = self.tmp_path / "repo"
        self.path.mkdir()
        git(self.path, "init", "-q", "-b", "master")

    def test_an_interpreter_that_cannot_run_is_refused_and_nothing_is_written(
        self,
    ):
        self.patch(hooks, "interpreter", lambda: "/nowhere/python")

        with self.assertRaisesRegex(hooks.HooksError, "/nowhere/python"):
            GitFlow(self.path).install_hooks()

        self.assertFalse((self.path / ".git" / "hooks" / "pre-commit").exists())

    def test_hooks_written_but_failing_the_check_are_refused(self):
        self.patch(
            hooks,
            "shim",
            lambda _name, _python=None: '#!/bin/sh\n. "$(dirname "$0")/gitflow.sh"\n',
        )

        with self.assertRaisesRegex(
            hooks.HooksError, "gitflow.sh, which does not exist"
        ):
            GitFlow(self.path).install_hooks()
