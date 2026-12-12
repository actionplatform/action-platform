"""The plugin catalog files each plugin by the entry-point groups its package ships: deploy targets for Connect › Cloud, secret backends for Connect › Secrets."""

from __future__ import annotations

import unittest
from unittest import mock


def shipped(group: str) -> dict[str, str]:
    return {
        "action_platform.deploy_target": {"aws/lambda": "apx-aws-lambda"},
        "action_platform.secret_backend": {
            "aws-ssm": "apx-secrets-ssm",
            "orphan": "",
        },
    }.get(group, {})


class PluginKindsTest(unittest.TestCase):
    def test_each_package_gets_the_kinds_it_ships(self):
        from app.services.integrations.plugins.kinds import kinds_by_package

        with mock.patch(
            "action_platform.core.module.provider_packages", side_effect=shipped
        ):
            found = kinds_by_package()

        self.assertEqual(
            found, {"apx-aws-lambda": ["deploy"], "apx-secrets-ssm": ["secrets"]}
        )

    def test_the_catalog_row_carries_the_kinds(self):
        from app.services.integrations.plugins.manager import PluginManager

        with (
            mock.patch(
                "app.services.integrations.plugins.manager.kinds_by_package",
                return_value={"apx-secrets-ssm": ["secrets"]},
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
