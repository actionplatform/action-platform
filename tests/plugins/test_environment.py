from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from action_platform.core.security import destination
from action_platform.core.security.destination import NetworkPolicy
from action_platform.plugins import (
    FileOptions,
    base_env,
    hosted,
    machine_env,
    stored_options,
)


def on_platform():
    return mock.patch.object(destination, "POLICY", [NetworkPolicy(enforce=True)])


class Environment(unittest.TestCase):
    def test_a_machine_is_not_hosted_and_reads_its_environment(self):
        with mock.patch.dict("os.environ", {"DOKPLOY_URL": "https://d"}):
            self.assertFalse(hosted())
            self.assertEqual(machine_env().get("DOKPLOY_URL"), "https://d")

    def test_the_platform_reads_nothing_from_its_environment(self):
        with on_platform(), mock.patch.dict("os.environ", {"DOKPLOY_URL": "x"}):
            self.assertTrue(hosted())
            self.assertEqual(dict(machine_env()), {})

    def test_the_base_environment_keeps_only_the_allowed_names_and_the_grant(self):
        env = {"PATH": "/bin", "AP_AUTH_SECRET": "s", "AWS_SECRET_ACCESS_KEY": "w"}

        with mock.patch.dict("os.environ", env, clear=True):
            found = base_env({"AWS_SECRET_ACCESS_KEY": "granted"})

        self.assertEqual(found, {"PATH": "/bin", "AWS_SECRET_ACCESS_KEY": "granted"})

    def test_the_base_environment_without_a_grant(self):
        with mock.patch.dict("os.environ", {"HOME": "/h", "TOKEN": "t"}, clear=True):
            self.assertEqual(base_env(), {"HOME": "/h"})

    def test_the_options_handed_over_come_first(self):
        with TemporaryDirectory() as tmp:
            options = FileOptions("dokploy", Path(tmp))

            with on_platform():
                self.assertIs(stored_options("dokploy", options), options)

    def test_a_machine_falls_back_on_the_options_file(self):
        found = stored_options("dokploy")

        self.assertIsInstance(found, FileOptions)
        self.assertEqual(found.slug, "dokploy")

    def test_the_platform_has_no_options_file(self):
        with on_platform():
            self.assertEqual(stored_options("dokploy"), {})


if __name__ == "__main__":
    unittest.main()
