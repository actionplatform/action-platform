from pathlib import Path
from unittest import mock

from action_platform.plugins.installer import PipInstaller
from action_platform.testing.fixtures import TempCase


class UninstallFromTargetTest(TempCase):
    def test_record_entries_outside_the_target_are_ignored(self):
        root = Path(self.tmp_path) / "plugins"
        outside = Path(self.tmp_path) / "precious.txt"
        outside.write_text("keep", encoding="utf-8")
        (root / "apx_x-1.0.dist-info").mkdir(parents=True)
        (root / "apx_x").mkdir()
        (root / "apx_x" / "__init__.py").write_text("", encoding="utf-8")
        (root / "apx_x-1.0.dist-info" / "RECORD").write_text(
            "apx_x/__init__.py,,\n../precious.txt,,\n/etc/hosts,,\n", encoding="utf-8"
        )

        out = PipInstaller(target=str(root))._remove_from_target("apx-x")

        self.assertEqual(out, "removed 1 file(s)")
        self.assertTrue(outside.exists())
        self.assertFalse((root / "apx_x").exists())

    def test_a_symlink_named_in_record_is_unlinked_not_followed(self):
        root = Path(self.tmp_path) / "plugins"
        target = Path(self.tmp_path) / "elsewhere"
        target.mkdir()
        (target / "data").write_text("x", encoding="utf-8")
        (root / "apx_y-1.0.dist-info").mkdir(parents=True)
        (root / "link").symlink_to(target)
        (root / "apx_y-1.0.dist-info" / "RECORD").write_text(
            "link,,\nlink/data,,\n", encoding="utf-8"
        )

        PipInstaller(target=str(root))._remove_from_target("apx-y")

        self.assertTrue((target / "data").exists())
        self.assertFalse((root / "link").exists())


class PipArgumentsTest(TempCase):
    def run_install(self, **options):
        with mock.patch("subprocess.run") as run:
            run.return_value = mock.Mock(returncode=0, stdout="", stderr="")
            PipInstaller(**options).install("apx-x==1.0")

        return run.call_args.args[0]

    def test_global_pip_flags_come_before_the_subcommand(self):
        command = self.run_install()

        self.assertLess(
            command.index("--disable-pip-version-check"), command.index("install")
        )
        self.assertEqual(command[-2:], ["--", "apx-x==1.0"])

    def test_only_the_requirement_follows_the_separator(self):
        command = self.run_install(target="/tmp/plugins")

        self.assertEqual(command[command.index("--") + 1 :], ["apx-x==1.0"])

    def test_a_failing_pip_raises(self):
        from action_platform.plugins.registry import PluginError

        with mock.patch("subprocess.run") as run:
            run.return_value = mock.Mock(returncode=1, stdout="", stderr="boom")

            with self.assertRaises(PluginError):
                PipInstaller().install("apx-x")
