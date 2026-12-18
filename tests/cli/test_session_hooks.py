from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from typer.testing import CliRunner

from action_platform import __version__
from action_platform.cli import session_hooks
from action_platform.cli.commands import agent_hook
from action_platform.cli.setup import app

OTHER = {"type": "command", "command": "echo hi"}


class SessionHooksTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.claude = self.tmp / "claude"
        self.claude.mkdir()
        self.settings = self.claude / "settings.json"
        env = {
            "CLAUDE_CONFIG_DIR": str(self.claude),
            "AP_HOME": str(self.tmp / "ap"),
            "AP_TOKEN": "t",
        }
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AP_NO_AGENT_HOOKS", None)
        os.environ.pop("AP_PROFILE", None)

    def read(self) -> dict:
        return json.loads(self.settings.read_text(encoding="utf-8"))

    def write(self, data: dict) -> None:
        self.settings.write_text(json.dumps(data), encoding="utf-8")

    def commands(self, event: str) -> list[str]:
        return [
            entry["command"]
            for group in self.read().get("hooks", {}).get(event, [])
            for entry in group["hooks"]
        ]

    def test_install_keeps_other_hooks_and_backs_up(self):
        self.write({"model": "x", "hooks": {"SessionStart": [{"hooks": [OTHER]}]}})

        self.assertTrue(session_hooks.install())

        starts = self.commands("SessionStart")
        self.assertEqual(starts[0], "echo hi")
        self.assertTrue(starts[1].endswith("agent-sessions hook start"))
        self.assertTrue(
            self.commands("SessionEnd")[0].endswith("agent-sessions hook stop")
        )
        self.assertEqual(self.read()["model"], "x")
        self.assertTrue((self.claude / "settings.json.ap-backup").is_file())

    def test_install_is_idempotent(self):
        self.assertTrue(session_hooks.install())
        self.assertFalse(session_hooks.install())
        self.assertEqual(len(self.commands("SessionStart")), 1)

    def test_install_leaves_invalid_settings_alone(self):
        self.settings.write_text("{not json", encoding="utf-8")

        self.assertFalse(session_hooks.install())
        self.assertEqual(self.settings.read_text(encoding="utf-8"), "{not json")

    def test_uninstall_removes_only_ours(self):
        self.write({"hooks": {"SessionStart": [{"hooks": [OTHER]}]}})
        session_hooks.install()

        self.assertTrue(session_hooks.uninstall())
        self.assertEqual(self.read(), {"hooks": {"SessionStart": [{"hooks": [OTHER]}]}})
        self.assertFalse(session_hooks.uninstall())

    def test_auto_installs_once_per_version(self):
        session_hooks.auto()

        self.assertEqual(len(self.commands("SessionStart")), 1)
        self.assertEqual(
            json.loads(session_hooks.marker_path().read_text(encoding="utf-8"))[
                "version"
            ],
            __version__,
        )

        self.write({})
        session_hooks.auto()

        self.assertEqual(self.read(), {})

    def test_auto_skips_when_opted_out_by_env(self):
        with mock.patch.dict(os.environ, {"AP_NO_AGENT_HOOKS": "1"}):
            session_hooks.auto()

        self.assertFalse(self.settings.exists())

    def test_auto_skips_when_logged_out(self):
        os.environ.pop("AP_TOKEN")

        session_hooks.auto()

        self.assertFalse(self.settings.exists())
        self.assertFalse(session_hooks.marker_path().exists())

    def test_auto_skips_when_plugin_ships_the_hooks(self):
        plugins = self.claude / "plugins"
        plugins.mkdir()
        (plugins / "installed_plugins.json").write_text(
            json.dumps({"plugins": {"action-platform@action-platform": []}}),
            encoding="utf-8",
        )

        session_hooks.auto()

        self.assertFalse(self.settings.exists())

    def test_auto_never_raises(self):
        with mock.patch.object(session_hooks, "install", side_effect=OSError("boom")):
            session_hooks.auto()

    def test_commands_toggle_and_report(self):
        runner = CliRunner()

        self.assertIn(
            "added", runner.invoke(app, ["agent-sessions", "hook", "install"]).output
        )
        self.assertIn(
            "installed: yes",
            runner.invoke(app, ["agent-sessions", "hook", "status"]).output,
        )

        removed = runner.invoke(app, ["agent-sessions", "hook", "uninstall"])

        self.assertIn("removed from", removed.output)
        self.assertNotIn("hooks", self.read())

        session_hooks.auto()

        self.assertNotIn("hooks", self.read())
        self.assertIn(
            "opted out: yes",
            runner.invoke(app, ["agent-sessions", "hook", "status"]).output,
        )

    def test_start_opens_nothing_when_opted_out(self):
        session_hooks.opt_out()

        with mock.patch("action_platform.cli.commands.agent_hook._open") as opened:
            agent_hook._start({"session_id": "s"}, None)

        opened.assert_not_called()


if __name__ == "__main__":
    unittest.main()
