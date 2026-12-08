"""action_platform.cli.commands.gitflow — audit reports broken hooks and --fix reinstalls them; --install-hooks succeeds."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from action_platform.cli.commands import gitflow
from action_platform.core.flow import hooks
from tests.support import TempCase, git


class GitflowCommandTest(TempCase):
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
            "feat: x",
        )
        self.patch(Path, "cwd", classmethod(lambda _cls: self.path))
        self.hook = self.path / ".git" / "hooks" / "pre-commit"
        self.hook.write_text(
            f'#!/bin/sh\n{hooks.MARK}\n. "$(dirname "$0")/gitflow.sh"\n',
            encoding="utf-8",
        )
        self.hook.chmod(0o755)

    def run_cli(self, *args: str):
        return CliRunner().invoke(gitflow.app, list(args))

    def test_the_audit_names_the_broken_hook_and_the_fix(self):
        result = self.run_cli("audit")

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn(
            "pre-commit: calls gitflow.sh, which does not exist", result.output
        )
        self.assertIn("audit --fix", result.output)

    def test_fix_reinstalls_the_hooks_before_auditing(self):
        result = self.run_cli("audit", "--fix")

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("reinstalled", result.output)
        self.assertNotIn("gitflow.sh", result.output)
        self.assertNotIn("gitflow.sh", self.hook.read_text(encoding="utf-8"))

    def test_install_hooks_exits_cleanly(self):
        result = self.run_cli("audit", "--install-hooks")

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("hooks installed", result.output)
