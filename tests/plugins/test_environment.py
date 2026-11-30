from __future__ import annotations

import unittest
from unittest import mock

from action_platform.core.security import destination
from action_platform.core.security.destination import NetworkPolicy
from action_platform.plugins import base_env, hosted, machine_env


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


if __name__ == "__main__":
    unittest.main()
