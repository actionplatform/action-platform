from __future__ import annotations

import json

from typer.testing import CliRunner

from action_platform.cli.commands import plugins
from action_platform.core.exception import ActionPlatformError
from action_platform.remote import client
from action_platform.remote.schemas import PluginOptionsResult
from tests.support import TempCase


class Platform:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def set_plugin_options(self, plugin, options, organization=None):
        self.calls.append((plugin, options, organization))

        if "registry_password" in options:
            raise ActionPlatformError("registry_password is a secret")

        return PluginOptionsResult(plugin=plugin, options=options, secrets=["api_key"])


class PluginsCommandTest(TempCase):
    def run_with(self, *args: str):
        self.platform = Platform()
        self.patch(
            client.Remote, "from_credentials", classmethod(lambda cls: self.platform)
        )

        return CliRunner().invoke(plugins.app, ["options", "update", *args])

    def test_without_yes_it_only_says_what_it_would_set(self):
        result = self.run_with("dokploy", "registry_username=ci-bot")

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("dry run", result.output)
        self.assertEqual(self.platform.calls, [])

    def test_yes_sets_the_options_and_prints_the_answer(self):
        result = self.run_with(
            "dokploy", "registry_username=ci-bot", "--organization", "acme", "--yes"
        )

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(
            self.platform.calls,
            [("dokploy", {"registry_username": "ci-bot"}, "acme")],
        )
        self.assertEqual(json.loads(result.output)["secrets"], ["api_key"])

    def test_a_pair_without_a_value_separator_is_refused(self):
        result = self.run_with("dokploy", "registry_username", "--yes")

        self.assertNotEqual(result.exit_code, 0)
        self.assertEqual(self.platform.calls, [])

    def test_a_secret_is_refused_by_the_platform_client(self):
        result = self.run_with("dokploy", "registry_password=tok", "--yes")

        self.assertNotEqual(result.exit_code, 0)
