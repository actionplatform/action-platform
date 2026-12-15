from __future__ import annotations

import unittest

from action_platform.core.exception import ActionPlatformError
from action_platform.remote import client

CATALOG = {
    "plugins": [
        {
            "slug": "dokploy",
            "name": "Dokploy",
            "options": [
                {"key": "url", "label": "Dokploy URL", "kind": "url"},
                {"key": "api_key", "label": "API key", "kind": "secret"},
                {
                    "key": "registry_username",
                    "label": "Registry username",
                    "kind": "text",
                },
                {
                    "key": "registry_password",
                    "label": "Registry password",
                    "kind": "secret",
                },
            ],
        }
    ]
}


class Recorded(client.Remote):
    def __init__(self) -> None:
        super().__init__("https://p.example", "tok")
        self.sent: list[tuple] = []
        self.held = {"options": {"url": "https://dok.test"}, "secrets": ["api_key"]}

    def _call(self, method, path, body=None, organization=None, timeout=60, **query):
        self.sent.append((method, path, body, organization))

        if path == "plugins":
            return CATALOG

        if method == "PUT":
            return {"options": body["options"], "secrets": self.held["secrets"]}

        return self.held

    def writes(self) -> list[tuple]:
        return [call for call in self.sent if call[0] == "PUT"]


class PluginOptionsTest(unittest.TestCase):
    def setUp(self):
        self.remote = Recorded()

    def test_a_plain_option_is_merged_over_what_the_plugin_holds(self):
        result = self.remote.set_plugin_options(
            "dokploy", {"registry_username": "ci-bot"}, "acme"
        )

        self.assertEqual(
            self.remote.writes(),
            [
                (
                    "PUT",
                    "plugins/dokploy/options",
                    {
                        "options": {
                            "url": "https://dok.test",
                            "registry_username": "ci-bot",
                        }
                    },
                    "acme",
                )
            ],
        )
        self.assertEqual(result.plugin, "dokploy")
        self.assertEqual(result.options["registry_username"], "ci-bot")
        self.assertEqual(result.secrets, ["api_key"])

    def test_a_secret_option_is_refused_before_anything_is_written(self):
        with self.assertRaises(ActionPlatformError) as raised:
            self.remote.set_plugin_options(
                "dokploy", {"registry_username": "ci-bot", "registry_password": "tok"}
            )

        self.assertIn("registry_password is a secret", str(raised.exception))
        self.assertIn("Plugins > Dokploy > Configure", str(raised.exception))
        self.assertNotIn("tok", str(raised.exception))
        self.assertEqual(self.remote.writes(), [])
        self.assertFalse(any(call[1].endswith("/options") for call in self.remote.sent))

    def test_an_option_the_plugin_does_not_have_is_refused(self):
        with self.assertRaises(ActionPlatformError) as raised:
            self.remote.set_plugin_options("dokploy", {"region": "eu"})

        self.assertIn("no option region", str(raised.exception))
        self.assertEqual(self.remote.writes(), [])

    def test_a_plugin_the_platform_does_not_have_is_refused(self):
        with self.assertRaises(ActionPlatformError) as raised:
            self.remote.set_plugin_options("nothing", {"url": "x"})

        self.assertIn("no plugin 'nothing'", str(raised.exception))
        self.assertEqual(self.remote.writes(), [])
