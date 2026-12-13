"""The plugin catalog files each plugin by the entry points it ships: deploy targets for Connect › Cloud, secret backends for Connect › Secrets."""

from __future__ import annotations

import unittest
from unittest import mock


def shipped(group: str) -> dict[str, str]:
    return {
        "action_platform.deploy_target": {
            "aws/lambda": "apx-aws",
            "aws/amplify": "apx-aws",
        },
        "action_platform.secret_backend": {
            "aws-ssm": "apx-aws",
            "orphan": "",
        },
    }.get(group, {})


class PluginKindsTest(unittest.TestCase):
    def test_each_slug_gets_the_kinds_it_ships(self):
        from app.services.integrations.plugins.kinds import kinds_by_slug

        with mock.patch(
            "action_platform.core.module.provider_packages", side_effect=shipped
        ):
            found = kinds_by_slug()

        self.assertEqual(
            found,
            {
                "aws-lambda": ["deploy"],
                "aws-amplify": ["deploy"],
                "aws-ssm": ["secrets"],
            },
        )

    def test_one_package_with_many_plugins_keeps_them_apart(self):
        from app.services.integrations.plugins.kinds import kinds_by_slug

        with mock.patch(
            "action_platform.core.module.provider_packages", side_effect=shipped
        ):
            found = kinds_by_slug()

        self.assertNotIn("secrets", found["aws-lambda"])
        self.assertNotIn("deploy", found["aws-ssm"])

    def test_the_catalog_row_carries_the_kinds(self):
        from app.services.integrations.plugins.manager import PluginManager

        with (
            mock.patch(
                "app.services.integrations.plugins.manager.kinds_by_slug",
                return_value={"secrets-ssm": ["secrets"]},
            ),
            mock.patch(
                "app.services.integrations.plugins.manager.registry"
            ) as registry,
            mock.patch.object(PluginManager, "latest", return_value={}),
        ):
            registry.FAILURES = {}
            registry.installed.return_value.enabled.return_value = []
            registry.installed.return_value.rows.return_value = [
                {
                    "slug": "secrets-ssm",
                    "name": "SSM",
                    "package": "apx-secrets-ssm",
                    "version": "0.1.0",
                    "description": "",
                    "min_core": "",
                    "needs": [],
                    "options": [],
                }
            ]
            rows = PluginManager(None).catalog()["plugins"]

        self.assertEqual(rows[0]["kinds"], ["secrets"])


if __name__ == "__main__":
    unittest.main()
