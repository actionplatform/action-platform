"""Platform services: `service add secrets` records `secrets = "platform"` and copies no template."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from action_platform.core.exception import TemplateError
from action_platform.core.scaffold.platform_services import (
    PROVIDER,
    enable_platform_service,
    is_platform_service,
)


class PlatformServicesTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.root / "platform.toml").write_text(
            '[project]\nname = "demo"\n', encoding="utf-8"
        )

    def test_secrets_is_a_platform_service(self):
        self.assertTrue(is_platform_service("secrets"))
        self.assertFalse(is_platform_service("postgres"))

    def test_enabling_records_the_platform_provider(self):
        self.assertEqual(enable_platform_service(self.root, "secrets"), PROVIDER)

        text = (self.root / "platform.toml").read_text(encoding="utf-8")

        self.assertIn('[services]\nsecrets = "platform"', text)
        self.assertFalse((self.root / "services").exists())

    def test_another_provider_is_refused(self):
        with self.assertRaises(TemplateError):
            enable_platform_service(self.root, "secrets", "aws")
