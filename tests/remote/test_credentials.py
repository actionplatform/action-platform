"""action_platform.remote.credentials — token in the OS keyring, file fallback, migration and environment overrides."""

from __future__ import annotations

import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

from keyring.backend import KeyringBackend

from action_platform.remote import credentials
from tests.support import TempCase


class BrokenKeyring(KeyringBackend):
    priority = 1  # type: ignore[assignment]

    def get_password(self, service, username):
        raise RuntimeError("locked")

    def set_password(self, service, username, password):
        raise RuntimeError("locked")

    def delete_password(self, service, username):
        raise RuntimeError("locked")


class CredentialsTest(TempCase):
    def setUp(self):
        super().setUp()
        self.setenv("AP_HOME", str(self.tmp_path))
        self.delenv("AP_PROFILE")
        self.delenv("AP_SERVER")
        self.delenv("AP_TOKEN")
        self.file = self.tmp_path / "action-platform" / "credentials.json"

    def stored(self):
        return json.loads(self.file.read_text(encoding="utf-8"))

    def test_roundtrip_keeps_the_token_in_the_keyring(self):
        self.assertIsNone(credentials.load())

        creds = credentials.Credentials("https://p.example", "tok", "read")
        credentials.save(creds)

        self.assertEqual(
            self.stored(), {"server": "https://p.example", "scope": "read"}
        )
        self.assertEqual(list(self.keyring.items.values()), ["tok"])
        self.assertEqual(credentials.load(), creds)
        self.assertTrue(credentials.clear())
        self.assertFalse(self.file.exists())
        self.assertEqual(self.keyring.items, {})
        self.assertIsNone(credentials.load())

    def test_profiles_have_their_own_entry(self):
        credentials.save(credentials.Credentials("https://d.example", "t0"))
        self.setenv("AP_PROFILE", "abc")

        self.assertIsNone(credentials.load())

        credentials.save(credentials.Credentials("https://a.example", "t1"))

        self.assertEqual(len(self.keyring.items), 2)
        self.assertEqual(credentials.load().token, "t1")

        credentials.clear()

        self.assertEqual(list(self.keyring.items.values()), ["t0"])

        self.delenv("AP_PROFILE")

        self.assertEqual(credentials.load().token, "t0")

    def test_a_token_in_the_file_moves_to_the_keyring_on_first_read(self):
        self.file.parent.mkdir(parents=True)
        self.file.write_text(
            json.dumps(
                {"server": "https://p.example", "token": "old", "scope": "read"}
            ),
            encoding="utf-8",
        )

        self.assertEqual(
            credentials.load(),
            credentials.Credentials("https://p.example", "old", "read"),
        )
        self.assertEqual(list(self.keyring.items.values()), ["old"])
        self.assertNotIn("token", self.stored())
        self.assertEqual(credentials.load().token, "old")

    def test_without_a_keyring_the_token_stays_in_a_private_file(self):
        self.use_keyring()
        creds = credentials.Credentials("https://p.example", "tok")

        err = StringIO()
        with redirect_stderr(err):
            credentials.save(creds)

        self.assertEqual(self.stored()["token"], "tok")
        self.assertEqual(credentials.load(), creds)

        if os.name == "nt":
            self.assertIn("warning", err.getvalue())
        else:
            self.assertEqual(self.file.stat().st_mode & 0o777, 0o600)

        self.assertTrue(credentials.clear())
        self.assertIsNone(credentials.load())

    @unittest.skipIf(os.name == "nt", "the mode is only a read-only flag on Windows")
    def test_the_fallback_file_is_mode_600(self):
        self.use_keyring()
        credentials.save(credentials.Credentials("https://p.example", "tok"))

        self.assertEqual(self.file.stat().st_mode & 0o777, 0o600)

    def test_the_fallback_warning_never_reaches_stdout(self):
        self.use_keyring()
        out = StringIO()

        with redirect_stdout(out), redirect_stderr(StringIO()):
            credentials.save(credentials.Credentials("https://p.example", "tok"))

        self.assertEqual(out.getvalue(), "")

    def test_a_failing_backend_falls_back_to_the_file(self):
        self.use_keyring(BrokenKeyring())
        creds = credentials.Credentials("https://p.example", "tok")

        with redirect_stderr(StringIO()):
            credentials.save(creds)

        self.assertEqual(self.stored()["token"], "tok")
        self.assertEqual(credentials.load(), creds)
        self.assertTrue(credentials.clear())

    def test_a_token_stays_in_the_file_when_the_keyring_cannot_take_it(self):
        self.use_keyring(BrokenKeyring())
        self.file.parent.mkdir(parents=True)
        self.file.write_text(
            json.dumps({"server": "https://p.example", "token": "old"}),
            encoding="utf-8",
        )

        self.assertEqual(credentials.load().token, "old")
        self.assertEqual(self.stored()["token"], "old")

    def test_a_file_without_its_token_is_not_a_login(self):
        credentials.save(credentials.Credentials("https://p.example", "tok"))
        self.keyring.items.clear()

        self.assertIsNone(credentials.load())

    def test_environment_wins(self):
        self.setenv("AP_SERVER", "https://env.example")
        self.setenv("AP_TOKEN", "env-tok")

        self.assertEqual(
            credentials.load(),
            credentials.Credentials("https://env.example", "env-tok"),
        )
