from __future__ import annotations

import typer

from action_platform.cli.commands.gitflow import check
from action_platform.core.config import Config
from action_platform.core.flow.protection import enforce_by_default
from action_platform.core.manifest import Manifest
from action_platform.core.release.changelog import prepend
from tests.support import TempCase

TEXT = "ação Áreas Íris Ðata Ýes"


class CommitMessageTest(TempCase):
    def test_non_ascii_message_file_is_read_as_utf8(self):
        message = self.tmp_path / "COMMIT_EDITMSG"
        message.write_bytes(f"feat(api): {TEXT}\n".encode())

        check("commit-msg", [str(message)])

    def test_message_is_checked_through_its_real_text(self):
        message = self.tmp_path / "COMMIT_EDITMSG"
        message.write_bytes(f"update {TEXT}\n".encode())

        with self.assertRaises(typer.Exit):
            check("commit-msg", [str(message)])

    def test_invalid_bytes_do_not_crash_the_hook(self):
        message = self.tmp_path / "COMMIT_EDITMSG"
        message.write_bytes(b"feat: caf\xe9\n")

        check("commit-msg", [str(message)])


class ManifestTest(TempCase):
    def test_platform_toml_round_trip(self):
        path = self.tmp_path / "platform.toml"
        path.write_bytes(f'[project]\nname = "x"\ndescription = "{TEXT}"\n'.encode())

        manifest = Manifest(path)

        self.assertEqual(manifest.project["description"], TEXT)
        self.assertEqual(Config.from_toml(path).project_name, "x")

        manifest.set_deploy_target("aws/lambda")

        self.assertEqual(Manifest(path).project["description"], TEXT)
        self.assertIn(TEXT.encode(), path.read_bytes())

    def test_description_written_is_utf8_bytes(self):
        path = self.tmp_path / "platform.toml"
        path.write_bytes(b'[project]\nname = "x"\n')

        Manifest(path).set_description(TEXT)

        self.assertIn(TEXT.encode(), path.read_bytes())
        self.assertEqual(Manifest(path).project["description"], TEXT)


class GeneratedFilesTest(TempCase):
    def test_changelog_is_utf8_bytes(self):
        path = self.tmp_path / "CHANGELOG.md"

        prepend(path, f"## 1.0.0\n\n- {TEXT}\n")

        self.assertIn(TEXT, path.read_bytes().decode("utf-8"))

    def test_protection_defaults_keep_existing_text(self):
        path = self.tmp_path / "platform.toml"
        path.write_bytes(f'[project]\ndescription = "{TEXT}"\n'.encode())

        self.assertTrue(enforce_by_default(path))

        written = path.read_bytes().decode("utf-8")

        self.assertIn(TEXT, written)
        self.assertIn("[gitflow.protection]", written)
